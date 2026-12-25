/**
 * api.js - Centralized API and WebSocket client for Traceur EMINES
 */

// Remplacement de 'localhost' par '127.0.0.1' pour éviter le timeout DNS IPv6 de Windows
// Gestion du cas où le fichier est ouvert en local (file://) où hostname est vide
let host = window.location.hostname;
if (!host || host === 'localhost') {
    host = '127.0.0.1';
}
const API_BASE = `http://${host}:8000/api`;
const WS_URL = `ws://${host}:8000/ws`;

class MachineAPI {
    constructor() {
        this.ws = null;
        this.state = {
            connected: false,
            port: null,
            status: 'DISCONNECTED',
            running: false,
            paused: false,
            x: 0, y: 0, z: 0
        };
        this.onStateUpdate  = null;
        this.onProgress     = null;
        this.onLog          = null;
        this.onJobFinished  = null;
        this.onJobFailed    = null;
    }

    init() {
        this.connectWS();
    }

    connectWS() {
        if (this.ws) return;
        this.ws = new WebSocket(WS_URL);

        this.ws.onopen = () => {
            console.log('✅ WebSocket Connecté');
        };

        this.ws.onmessage = (event) => {
            const msg = JSON.parse(event.data);
            if (msg.type === 'state') {
                const prevStatus = this.state.status;
                this.state = { ...this.state, ...msg.data };
                if (this.onStateUpdate) this.onStateUpdate(this.state);

                // Detect job completion or failure
                if ((prevStatus === 'RUNNING' || prevStatus === 'PAUSED') && this.state.status === 'IDLE') {
                    if (this.onJobFinished) this.onJobFinished();
                } else if ((prevStatus === 'RUNNING' || prevStatus === 'PAUSED') && this.state.status === 'ERROR') {
                    if (this.onJobFailed) this.onJobFailed();
                }
            } else if (msg.type === 'position') {
                this.state.x = msg.data.x;
                this.state.y = msg.data.y;
                this.state.z = msg.data.z;
                if (this.onStateUpdate) this.onStateUpdate(this.state);
            } else if (msg.type === 'progress') {
                this.state.x = msg.data.x;
                this.state.y = msg.data.y;
                this.state.z = msg.data.z;
                if (this.onProgress) this.onProgress(msg.data);
                if (this.onStateUpdate) this.onStateUpdate(this.state);
            } else if (msg.type === 'log') {
                if (this.onLog) this.onLog(msg.data);
            }
        };

        this.ws.onclose = () => {
            console.log('❌ WebSocket Déconnecté. Tentative de reconnexion...');
            this.ws = null;
            this.state.connected = false;
            this.state.status = 'DISCONNECTED';
            if (this.onStateUpdate) this.onStateUpdate(this.state);
            setTimeout(() => this.connectWS(), 1500); // fast reconnect (was 3s)
        };
    }

    // -- REST API Wrappers --
    async getPorts() {
        try {
            const res = await fetch(`${API_BASE}/ports`);
            return await res.json();
        } catch (e) { console.error('getPorts error:', e); return { ports: [] }; }
    }

    async connectPort(port, baud = 115200, autoHome = true) {
        try {
            const res = await fetch(`${API_BASE}/connect`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ port, baud, auto_home: autoHome })
            });
            return await res.json();
        } catch (e) { console.error('connectPort error:', e); return { success: false }; }
    }

    async disconnectPort() {
        try {
            const res = await fetch(`${API_BASE}/disconnect`, { method: 'POST' });
            return await res.json();
        } catch (e) { console.error('disconnectPort error:', e); return { success: false }; }
    }

    async moveXY(x, y, speed = 40) {
        try {
            const res = await fetch(`${API_BASE}/move/xy`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ x, y, speed })
            });
            return await res.json();
        } catch (e) { console.error('moveXY error:', e); return {}; }
    }

    async moveZ(z_mm, speed = 10) {
        try {
            const res = await fetch(`${API_BASE}/move/z`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ z_mm, speed })
            });
            return await res.json();
        } catch (e) { console.error('moveZ error:', e); return {}; }
    }

    // Joystick incrémental : envoie un déplacement relatif sur un axe
    async jog(axis, dist, speed = 40) {
        try {
            const res = await fetch(`${API_BASE}/jog`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ axis, dist, speed })
            });
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Jog failed');
            }
            return await res.json();
        } catch (e) { console.error('jog error:', e); throw e; }
    }

    async setZZero(btn = null) {
        try {
            const res = await fetch(`${API_BASE}/move/z/set_zero`, { method: 'POST' });
            if (btn) {
                const oldHtml = btn.innerHTML;
                btn.innerHTML = '✔ Zéro Z Défini';
                btn.style.background = 'var(--green)';
                btn.style.color = '#fff';
                setTimeout(() => {
                    btn.innerHTML = oldHtml;
                    btn.style.background = '';
                    btn.style.color = '';
                }, 1000);
            }
            return await res.json();
        } catch (e) { console.error('setZZero error:', e); return {}; }
    }
    async setXYZero(btn = null) {
        try {
            const res = await fetch(`${API_BASE}/move/xy/set_zero`, { method: 'POST' });
            if (btn) {
                const oldHtml = btn.innerHTML;
                btn.innerHTML = '✔ Zéro XY Défini';
                btn.style.background = 'var(--green)';
                btn.style.color = '#fff';
                setTimeout(() => {
                    btn.innerHTML = oldHtml;
                    btn.style.background = '';
                    btn.style.color = '';
                }, 1000);
            }
            return await res.json();
        } catch (e) { console.error('setXYZero error:', e); return {}; }
    }

    async goHome() {
        try {
            const res = await fetch(`${API_BASE}/home`, { method: 'POST' });
            return await res.json();
        } catch (e) { console.error('goHome error:', e); return {}; }
    }

    // Retour à l'origine logicielle (définie par Set Zero) — sans homing matériel
    async goOrigin() {
        try {
            const res = await fetch(`${API_BASE}/move/origin`, { method: 'POST' });
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'GoOrigin failed');
            }
            return await res.json();
        } catch (e) { console.error('goOrigin error:', e); throw e; }
    }

    async runGcode(lines, name = "Sans titre") {
        try {
            // Load GCode
            const loadRes = await fetch(`${API_BASE}/gcode/load`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ lines, name })
            });
            const loadData = await loadRes.json();
            // Start execution
            const res = await fetch(`${API_BASE}/gcode/start`, { method: 'POST' });
            const startData = await res.json();
            return { ...startData, processedLines: loadData.lines };
        } catch (e) { console.error('runGcode error:', e); throw e; }
    }

    async pauseGcode() {
        try {
            const res = await fetch(`${API_BASE}/gcode/pause`, { method: 'POST' });
            return await res.json();
        } catch (e) { console.error('pauseGcode error:', e); return {}; }
    }

    async resumeGcode() {
        try {
            const res = await fetch(`${API_BASE}/gcode/resume`, { method: 'POST' });
            return await res.json();
        } catch (e) { console.error('resumeGcode error:', e); return {}; }
    }

    async stopGcode() {
        try {
            const res = await fetch(`${API_BASE}/gcode/stop`, { method: 'POST' });
            return await res.json();
        } catch (e) { console.error('stopGcode error:', e); return {}; }
    }

    setSpeed(speed) {
        this.state.speed = speed;
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ type: 'set_speed', speed: parseFloat(speed) }));
        }
    }
}

// Instantiate a global singleton
const machineAPI = new MachineAPI();
window.machineAPI = machineAPI;
