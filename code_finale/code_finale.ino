// =========================================================================
//                  CONFIGURATION DES BROCHES (PINS)
// =========================================================================

// Broches Moteur 1 (Axe CoreXY - Moteur A)
const int stepPin1   = 7;
const int dirPin1    = 6;
const int enablePin1 = 5;
const int sensorPin1 = 48;   

// Broches Moteur 2 (Axe CoreXY - Moteur B)
const int stepPin2   = 4;
const int dirPin2    = 3;
const int enablePin2 = 2;
const int sensorPin2 = 52;  

// Broches Moteur 3 (Axe Z)
const int stepPinZ   = 10;
const int dirPinZ    = 9;
const int enablePinZ = 8;
const int sensorPinZ = 50; 

// =========================================================================
//                  PARAMÈTRES PHYSIQUES & MÉCANIQUES
// =========================================================================
const int    stepsPerRevolution = 1600;

const double PULLEY_RADIUS      = 6.30;
const double Z_STEP_PITCH       = 8.0;   // Pas de la vis Z (ex: Vis trapézoïdale T8)
const double MAX_X              = 300.0;
const double MAX_Y              = 300.0;
const double MAX_Z              = 100.0;

const long   DELAY_MIN_US       = 0; // Aucune limite de vitesse imposee
const float  HOMING_Z_RPM       = 75.0;  // ~10mm/s
const float  HOMING_XY_RPM      = 38.0;  // ~25mm/s
const long   STEP_PULSE_US      = 5;
const int    MARGIN_STEPS_Z     = 200; // Recul de sécurité après activation capteur (200 pas = 1mm)

// Logique des capteurs (Modifier si le homing s'arrête instantanément)
// LOW  = Le capteur passe à 0V quand il est activé (Normalement Ouvert avec PULLUP)
// HIGH = Le capteur passe à 5V quand il est activé (Normalement Fermé avec PULLUP)
const int SENSOR_Z_ACTIVE_STATE  = LOW; 
const int SENSOR_XY_ACTIVE_STATE = LOW;

// Direction de recul après activation capteur
// Si le moteur recule dans le MAUVAIS sens → inverser la valeur (LOW↔HIGH)
const int DIR_RECUL_Z  = HIGH; // HIGH = s'écarter du capteur Z (vers le bas)
const int DIR_RECUL_Y  = HIGH; // Direction opposée au capteur Y
const int DIR_RECUL_Y2 = LOW;  // Direction moteur 2 lors du recul Y
const int DIR_RECUL_X  = LOW;  // Direction opposée au capteur X

// =========================================================================
//                          VARIABLES ÉTAT SYSTÈME
// =========================================================================
long   currentSteps1 = 0;
long   currentSteps2 = 0;

double currentX      = 0.0;
double currentY      = 0.0;
double targetX       = 0.0;
double targetY       = 0.0;

double currentAngle1 = 0.0;
double currentAngle2 = 0.0;
double targetAngle1  = 0.0;
double targetAngle2  = 0.0;

double Xmax_homed    = 0.0;
double Ymax_homed    = 0.0;

long   currentZ      = 0;
long   Zmax          = 0;
double targetZ       = 0.0;
double targetAngle3  = 0.0;
bool   homingZDone   = false;
bool   systemReady   = false; 

// =========================================================================
//                          FONCTION CONFIGURATION (SETUP)
// =========================================================================
void setup() {
  // Configuration Axe XY - Moteur 1
  pinMode(stepPin1,   OUTPUT);
  pinMode(dirPin1,    OUTPUT);
  pinMode(enablePin1, OUTPUT);
  pinMode(sensorPin1, INPUT_PULLUP);

  // Configuration Axe XY - Moteur 2
  pinMode(stepPin2,   OUTPUT);
  pinMode(dirPin2,    OUTPUT);
  pinMode(enablePin2, OUTPUT);
  pinMode(sensorPin2, INPUT_PULLUP);

  digitalWrite(stepPin1,   LOW);
  digitalWrite(stepPin2,   LOW);
  digitalWrite(enablePin1, LOW); // Active le driver XY (LOW = Actif)
  digitalWrite(enablePin2, LOW); // Active le driver XY (LOW = Actif)

  // Configuration Axe Z - Moteur 3
  pinMode(stepPinZ,   OUTPUT);
  pinMode(dirPinZ,    OUTPUT);
  pinMode(enablePinZ, OUTPUT);  
  pinMode(sensorPinZ, INPUT_PULLUP);
  
  digitalWrite(stepPinZ,   LOW);
  digitalWrite(dirPinZ,    LOW);
  digitalWrite(enablePinZ, LOW); // Active le driver Z (LOW = Actif)

  // Initialisation Liaison Série
  Serial.begin(115200);
  Serial.println("=== SYSTEME 3 AXES ===");
  Serial.println("Initialisation en cours...");
  Serial.println("");
  Serial.println("En attente de la commande HOME pour demarrer...");
  Serial.println("  Envoyez : HOME ou home");
  Serial.println("");
  Serial.println("=== SYSTEME PRET ===");
  Serial.print("MAX_X="); Serial.print(MAX_X, 2); Serial.print(" mm  ");
  Serial.print("MAX_Y="); Serial.print(MAX_Y, 2); Serial.print(" mm  ");
  Serial.print("MAX_Z="); Serial.print(MAX_Z, 2); Serial.println(" mm");
  Serial.println("");
  Serial.println("Commandes XY : v[mm/s]x[X]y[Y]       ex: v50x100y50");
  Serial.println("Commandes Z  : m[mm]v[mm/s]          ex: m25.5v10");
  Serial.println("               b  -> Z=0 (position initiale)");
  Serial.println("               h  -> Z=Zmax (proche capteur)");
  Serial.println("               z  -> Definir position actuelle = Z zero piece");
  Serial.println("               HOME -> Lancer l'initialisation des 3 axes");
}

// =========================================================================
//                          BOUCLE PRINCIPALE (LOOP)
// =========================================================================
void loop() {
  if (Serial.available()) {
    String input = Serial.readStringUntil('\n');
    input.trim();

    // --- Commande HOME ---
    if (input == "HOME" || input == "home") {
      Serial.println("[HOME] Lancement de l'initialisation 3 axes...");
      systemReady = false;
      initialisation_Z();
      homing_XY();
      systemReady = true;
      Serial.println("=== SYSTEME EN LIGNE ET PRET ===");
      Serial.println("ok");
      return;
    }

    // Bloquer les commandes si le homing initial n'est pas fait
    if (!systemReady) {
      Serial.println("ERREUR : SYSTEME NON INITIALISE — Envoyez HOME d'abord !");
      return;
    }

    // --- Commande 'b' : Retour Base Z=0 ---
    if (input == "b" || input == "B") {
      Serial.println("[Z - MODE B] Retour a Z=0...");
      allerAZ(0, HOMING_Z_RPM);
      Serial.println("ok");
      return;
    }

    // --- Commande TEST : Diagnostic des capteurs ---
    if (input == "TEST" || input == "test") {
      Serial.println("=== DIAGNOSTIC DES CAPTEURS ===");
      Serial.print("Capteur Z (Pin 50) : "); 
      Serial.println(digitalRead(sensorPinZ) == LOW ? "LOW (Touche/GND)" : "HIGH (Ouvert/5V)");
      Serial.print("Capteur X (Pin 48) : "); 
      Serial.println(digitalRead(sensorPin1) == LOW ? "LOW (Touche/GND)" : "HIGH (Ouvert/5V)");
      Serial.print("Capteur Y (Pin 52) : "); 
      Serial.println(digitalRead(sensorPin2) == LOW ? "LOW (Touche/GND)" : "HIGH (Ouvert/5V)");
      Serial.println("===============================");
      return;
    }

    // --- Commande 'h' : Retour Haut Z=Zmax ---
    if (input == "h" || input == "H") {
      Serial.println("[Z - MODE H] Retour a Z=Zmax...");
      allerAZ(Zmax, HOMING_Z_RPM);
      Serial.println("ok");
      return;
    }

    // --- Commande 'z' : Définir Z Origine Pièce ---
    if (input == "z" || input == "Z") {
      currentZ = 0;
      Serial.println("[Z - ZERO PIECE] Position actuelle definie comme Z=0 piece.");
      afficherPositionZ();
      Serial.println("ok");
      return;
    }

    // --- Commande Mouvement Manuel Z (ex: m25.5v10) ---
    if (input.indexOf('m') != -1 && input.indexOf('v') != -1
        && input.indexOf('x') == -1 && input.indexOf('y') == -1) {

      int   mIdx     = input.indexOf('m');
      int   vIdx     = input.indexOf('v');
      float targetMM = input.substring(mIdx + 1, vIdx).toFloat();
      float v_mms    = input.substring(vIdx + 1).toFloat();
      long  targetZSteps = mmToPasZ(targetMM);

      if (v_mms <= 0) {
        Serial.println("ERREUR : Vitesse (mm/s) invalide !");
        return;
      }
      // Z peut être négatif si l'utilisateur a défini son propre zéro pièce (Set Z=0)
      if (targetMM < -MAX_Z || targetMM > MAX_Z) {
        Serial.print("ERREUR : Z="); Serial.print(targetMM, 2);
        Serial.print(" mm hors limites [-"); Serial.print(MAX_Z, 2);
        Serial.print(", +"); Serial.print(MAX_Z, 2);
        Serial.println("] mm !");
        return;
      }

      Serial.print("[Z - MANUEL] Aller a Z="); Serial.print(targetMM, 2);
      Serial.print(" mm ("); Serial.print(targetZSteps);
      Serial.print(" pas) | Vitesse: "); Serial.print(v_mms, 1); Serial.println(" mm/s");
      allerAZ(targetZSteps, v_mms);
      Serial.println("ok");
      return;
    }

    // --- Commande Mouvement Déplacement XY (ex: v50x100y50) ---
    if (input.indexOf('v') != -1 && input.indexOf('x') != -1        && input.indexOf('y') != -1) {

      int vIdx = input.indexOf('v');
      int xIdx = input.indexOf('x');
      int yIdx = input.indexOf('y');

      float rpm_xy = input.substring(vIdx + 1, xIdx).toFloat();
      double X = input.substring(xIdx + 1, yIdx).toDouble();
      double Y = input.substring(yIdx + 1).toDouble();

      if (rpm_xy <= 0.0) {
        Serial.println("ERREUR : Vitesse invalide ! (Doit etre > 0 mm/s)");
        return;
      }
      if (X < 0.0 || X > MAX_X) {
        Serial.print("ERREUR : X="); Serial.print(X);
        Serial.print(" hors limites [0, "); Serial.print(MAX_X, 2);
        Serial.println("] mm !");
        return;
      }
      if (Y < 0.0 || Y > MAX_Y) {
        Serial.print("ERREUR : Y="); Serial.print(Y);
        Serial.print(" hors limites [0, "); Serial.print(MAX_Y, 2);
        Serial.println("] mm !");
        return;
      }

      Serial.print("[XY] V="); Serial.print(rpm_xy); Serial.print(" mm/s");
      Serial.print(" | X=");   Serial.print(X);
      Serial.print(" | Y=");   Serial.println(Y);
      
      executeMouvement_XY(X, Y, rpm_xy);
      Serial.println("ok");
      return;
    }

    Serial.println("Commande inconnue !");
  }
}

// =========================================================================
//                          FONCTIONS DE CALCULS
// =========================================================================
void updateTargetAngles() {
  double deltaX = -(targetX - currentX); // Inversion physique de l'axe X cinématique CoreXY
  double deltaY = targetY - currentY;

  targetAngle1 = currentAngle1 + degrees((deltaX + deltaY) / PULLEY_RADIUS);
  targetAngle2 = currentAngle2 + degrees((deltaX - deltaY) / PULLEY_RADIUS);
  
  targetAngle3 = (targetZ * 360.0) / Z_STEP_PITCH;
}

// Convertit une POSITION ABSOLUE en mm (depuis le zéro courant) en pas absolus
// cohérents avec currentZ.
// stepsPerRevolution = 1600, Z_STEP_PITCH = 8.0 mm/tour
long mmToPasZ(double mm) {
  return (long)(mm * (double)stepsPerRevolution / Z_STEP_PITCH);
}

long calculDelaiZ(float v_mms) {
  float stepsPerSecond = v_mms * ((float)stepsPerRevolution / Z_STEP_PITCH);
  long  d = (long)(1000000.0 / stepsPerSecond);
  if (d < 2 * STEP_PULSE_US) d = 2 * STEP_PULSE_US;
  return d;
}

// =========================================================================
//                      INITIALISATION ET MOUVEMENT Z
// =========================================================================
void initialisation_Z() {
  Serial.println("[Initialisation Z] Recherche du capteur fin de course...");

  float speed_mms = HOMING_Z_RPM * Z_STEP_PITCH / 60.0;
  long pulseDelay = calculDelaiZ(speed_mms);
  long delayHigh  = STEP_PULSE_US;
  long delayLow   = pulseDelay - STEP_PULSE_US;
  long stepsCount = 0;

  digitalWrite(dirPinZ, LOW); // Direction vers le capteur
  delayMicroseconds(10);

  // Avance vers le capteur tant qu'il n'est pas activé
  while (digitalRead(sensorPinZ) != SENSOR_Z_ACTIVE_STATE) {
    faireUnPasZ(delayHigh, delayLow);
    stepsCount++;
    
    // Sécurité : évite une boucle infinie si le moteur tourne dans le vide
    if (stepsCount > 40000) { 
      Serial.println("[ERREUR Z] Course trop longue ! Abort Homing Z.");
      return;
    }
  }

  Serial.print("[Initialisation Z] Capteur touche apres "); Serial.print(stepsCount); Serial.println(" pas.");
  Serial.print("[Initialisation Z] Recul de securite (Marge) de "); Serial.print(MARGIN_STEPS_Z); Serial.println(" pas...");
  
  digitalWrite(dirPinZ, HIGH); // Inverse la direction pour s'écarter du capteur
  delayMicroseconds(10);
  for (int i = 0; i < MARGIN_STEPS_Z; i++) {
    faireUnPasZ(delayHigh, delayLow);
  }
  
  Zmax     = stepsCount - MARGIN_STEPS_Z;
  currentZ = Zmax;

  double ZmaxMM = (double)Zmax * Z_STEP_PITCH / stepsPerRevolution;
  Serial.print("[Initialisation Z] Zmax physique enregistre = "); Serial.print(Zmax);
  Serial.print(" pas  ("); Serial.print(ZmaxMM, 2); Serial.println(" mm)");
  homingZDone = true;
}

// =========================================================================
//              SÉCURITÉ — LIBÉRATION CAPTEURS (Recul automatique)
// =========================================================================
/**
 * libererCapteur() — Vérifie si un capteur de fin de course est actif
 * et recule de MARGIN_STEPS_Z pas pour le libérer avant tout mouvement.
 *
 * axe : 'Z', 'X' ou 'Y'
 * Retourne : true si un recul a été effectué, false sinon.
 */
bool libererCapteur(char axe) {
  // Calcul du délai de recul (à vitesse sécurisée)
  float speed_z_mms  = HOMING_Z_RPM * Z_STEP_PITCH / 60.0;
  float safeDelay_z  = (float)calculDelaiZ(speed_z_mms);
  float revPerSec    = HOMING_XY_RPM / 60.0;
  long  safeDelay_xy = (long)((1000000.0 / (revPerSec * stepsPerRevolution)) / 2.0);

  if (axe == 'Z') {
    if (digitalRead(sensorPinZ) != SENSOR_Z_ACTIVE_STATE) return false;

    Serial.println("[libererCapteur Z] Capteur actif → Recul " + String(MARGIN_STEPS_Z) + " pas...");
    long dHigh = STEP_PULSE_US;
    long dLow  = (long)safeDelay_z - STEP_PULSE_US;
    if (dLow < 2) dLow = 2;

    digitalWrite(dirPinZ, HIGH); // S'écarte du capteur
    delayMicroseconds(10);
    for (int i = 0; i < MARGIN_STEPS_Z; i++) {
      faireUnPasZ(dHigh, dLow);
      currentZ--;
    }
    Serial.println("[libererCapteur Z] Libéré. currentZ ajusté.");
    return true;
  }

  if (axe == 'Y') {
    // BUG C6 FIX : sensorPin1 = capteur X (pin 48), sensorPin2 = capteur Y (pin 52)
    // La vérification du capteur Y doit utiliser sensorPin2
    if (digitalRead(sensorPin2) != SENSOR_XY_ACTIVE_STATE) return false;

    Serial.println("[libererCapteur Y] Capteur actif → Recul " + String(MARGIN_STEPS_Z) + " pas...");
    digitalWrite(dirPin1, HIGH); digitalWrite(dirPin2, LOW); // Opposé Y
    delayMicroseconds(5);
    for (int i = 0; i < MARGIN_STEPS_Z; i++) {
      digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
      delayMicroseconds(safeDelay_xy);
      digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
      delayMicroseconds(safeDelay_xy);
    }
    currentY += MARGIN_STEPS_Z * (TWO_PI / stepsPerRevolution) * PULLEY_RADIUS / 2.0;
    Serial.println("[libererCapteur Y] Libéré. currentY ajusté.");
    return true;
  }

  if (axe == 'X') {
    // BUG C6 FIX : la vérification du capteur X doit utiliser sensorPin1
    if (digitalRead(sensorPin1) != SENSOR_XY_ACTIVE_STATE) return false;

    Serial.println("[libererCapteur X] Capteur actif → Recul " + String(MARGIN_STEPS_Z) + " pas...");
    digitalWrite(dirPin1, LOW); digitalWrite(dirPin2, LOW); // Opposé X
    delayMicroseconds(5);
    for (int i = 0; i < MARGIN_STEPS_Z; i++) {
      digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
      delayMicroseconds(safeDelay_xy);
      digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
      delayMicroseconds(safeDelay_xy);
    }
    currentX -= MARGIN_STEPS_Z * (TWO_PI / stepsPerRevolution) * PULLEY_RADIUS / 2.0;
    Serial.println("[libererCapteur X] Libéré. currentX ajusté.");
    return true;
  }

  return false;
}

/**
 * libererTousLesCapteurs() — Vérifie et libère les 3 capteurs (Z, Y, X)
 * à appeler avant tout mouvement pour garantir qu'aucun capteur n'est actif.
 */
void libererTousLesCapteurs() {
  bool z = libererCapteur('Z');
  bool y = libererCapteur('Y');
  bool x = libererCapteur('X');
  if (z || y || x) {
    Serial.println("[Securite] Tous les capteurs actifs ont ete liberes.");
  }
}

/**
 * libererCapteursXY() — Vérifie et libère UNIQUEMENT les capteurs XY.
 * À appeler avant les mouvements XY pour ne pas perturber l'axe Z.
 */
void libererCapteursXY() {
  bool y = libererCapteur('Y');
  bool x = libererCapteur('X');
  if (y || x) {
    Serial.println("[Securite XY] Capteurs XY liberes.");
  }
}

void allerAZ(long targetSteps, float v_mms) {
  long pulseDelay = calculDelaiZ(v_mms);
  long delayHigh  = STEP_PULSE_US;
  long delayLow   = pulseDelay - STEP_PULSE_US;
  
  libererCapteur('Z');

  long stepsToMove = targetSteps - currentZ;

  if (stepsToMove == 0) {
    Serial.println("Z deja en position !");
    afficherPositionZ();
    return;
  }

  digitalWrite(dirPinZ, (stepsToMove > 0) ? LOW : HIGH);
  delayMicroseconds(10);
  long absSteps   = abs(stepsToMove);
  
  bool stoppedBySensor = false;

  long accelLimitZ = absSteps / 3;
  if (accelLimitZ > 400) accelLimitZ = 400;

  for (long i = 0; i < absSteps; i++) {
    if (digitalRead(sensorPinZ) == SENSOR_Z_ACTIVE_STATE) {
      Serial.println("ALERTE SÉCURITÉ : Capteur Z touche ! Arret d'urgence.");
      stoppedBySensor = true;
      break; 
    }

    float speedFactor = 1.0;
    if (accelLimitZ > 0) {
      if (i < accelLimitZ) {
        speedFactor = 4.0 - 3.0 * ((float)i / accelLimitZ);
      } else if (i >= absSteps - accelLimitZ) {
        long decelStep = i - (absSteps - accelLimitZ);
        speedFactor = 1.0 + 3.0 * ((float)decelStep / accelLimitZ);
      }
    }

    long currentDelayLow = (long)(delayLow * speedFactor);
    if (currentDelayLow < 2) currentDelayLow = 2; // Sécurité

    faireUnPasZ(delayHigh, currentDelayLow);
    
    if (stepsToMove > 0) currentZ++;
    else                 currentZ--;
  }

  if (stoppedBySensor) {
    Serial.println("Mouvement Z interrompu.");
  } else {
    Serial.println("Position Z atteinte.");
  }
  afficherPositionZ();
}

void faireUnPasZ(long delayHigh, long delayLow) {
  digitalWrite(stepPinZ, HIGH);
  delayMicroseconds(delayHigh);
  digitalWrite(stepPinZ, LOW);
  delayMicroseconds(delayLow);
}

void afficherPositionZ() {
  double currentMM = (double)currentZ * Z_STEP_PITCH / stepsPerRevolution;
  double ZmaxMM    = (double)Zmax * Z_STEP_PITCH / stepsPerRevolution;

  Serial.print("Position actuelle : Z="); Serial.print(currentMM, 2); Serial.print(" mm");
  if (Zmax > 0) {
    Serial.print("  (Zmax de reference="); Serial.print(ZmaxMM, 2); Serial.print(" mm)");
  }
  Serial.println("");
}

// =========================================================================
//                      INITIALISATION ET MOUVEMENT XY (CoreXY)
// =========================================================================
void homing_XY() {
  float speed_mms  = HOMING_XY_RPM * (2.0 * PI * PULLEY_RADIUS) / 60.0; 
  float revPerSec = speed_mms / (TWO_PI * PULLEY_RADIUS);
  float stepsPerSec = revPerSec * stepsPerRevolution;
  // BUG M5 FIX : Le cycle complet prend 2*pulseDelay (HIGH puis LOW). 
  // Donc pulseDelay = (1000000 / stepsPerSec) / 2.0
  long  pulseDelay = (long)((1000000.0 / stepsPerSec) / 2.0);

  Serial.println("[Initialisation XY] Alignement de l'axe Y...");
  long stepsY = 0;

  digitalWrite(dirPin1, LOW);
  digitalWrite(dirPin2, HIGH);

  while (true) {
    if (digitalRead(sensorPin1) == SENSOR_XY_ACTIVE_STATE) break;
    digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
    delayMicroseconds(pulseDelay);
    if (digitalRead(sensorPin1) == SENSOR_XY_ACTIVE_STATE) break;
    delayMicroseconds(pulseDelay);
    digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
    if (digitalRead(sensorPin1) == SENSOR_XY_ACTIVE_STATE) break;
    delayMicroseconds(pulseDelay * 2);
    stepsY++;
  }
  digitalWrite(stepPin1, LOW); digitalWrite(stepPin2, LOW);

  Ymax_homed = (stepsY * (TWO_PI / stepsPerRevolution)) * PULLEY_RADIUS;
  Serial.print("[Initialisation XY] Ymax calcule = "); Serial.print(Ymax_homed, 2); Serial.println(" mm");

  // Dégagement de sécurité sur Y (même marge que Z)
  digitalWrite(dirPin1, HIGH); digitalWrite(dirPin2, LOW);
  for (int i = 0; i < MARGIN_STEPS_Z; i++) {
    digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
    delayMicroseconds(pulseDelay * 2);
    digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
    delayMicroseconds(pulseDelay * 2);
  }

  Serial.println("[Initialisation XY] Alignement de l'axe X...");
  long stepsX = 0;

  digitalWrite(dirPin1, HIGH); digitalWrite(dirPin2, HIGH); 

  while (true) {
    if (digitalRead(sensorPin2) == SENSOR_XY_ACTIVE_STATE) break;
    digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
    delayMicroseconds(pulseDelay);
    if (digitalRead(sensorPin2) == SENSOR_XY_ACTIVE_STATE) break;
    delayMicroseconds(pulseDelay);
    digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
    if (digitalRead(sensorPin2) == SENSOR_XY_ACTIVE_STATE) break;
    delayMicroseconds(pulseDelay * 2);
    stepsX++;
  }
  digitalWrite(stepPin1, LOW); digitalWrite(stepPin2, LOW);

  Xmax_homed = (stepsX * (TWO_PI / stepsPerRevolution)) * PULLEY_RADIUS;
  Serial.print("[Initialisation XY] Xmax calcule = "); Serial.print(Xmax_homed, 2); Serial.println(" mm");

  // Dégagement de sécurité sur X (même marge que Z)
  digitalWrite(dirPin1, LOW); digitalWrite(dirPin2, LOW); 
  for (int i = 0; i < MARGIN_STEPS_Z; i++) {
    digitalWrite(stepPin1, HIGH); digitalWrite(stepPin2, HIGH);
    delayMicroseconds(pulseDelay * 2);
    digitalWrite(stepPin1, LOW);  digitalWrite(stepPin2, LOW);
    delayMicroseconds(pulseDelay * 2);
  }

  // Remise à zéro des coordonnées logiques
  currentSteps1 = 0; currentSteps2 = 0;
  currentX = 0.0;    currentY = 0.0;
  currentAngle1 = 0.0; currentAngle2 = 0.0;
  // ── BUG C4 FIX : Réinitialiser aussi les CIBLES pour que le prochain
  // mouvement calcule un delta correct (targ - current = 0 au départ)
  targetX = 0.0; targetY = 0.0;
  targetAngle1 = 0.0; targetAngle2 = 0.0;
  targetZ = 0.0; targetAngle3 = 0.0;

  Serial.println("[Initialisation XY] Reussie. Origine logique (0,0) calibree.");
}

void executeMouvement_XY(double Xn, double Yn, float V_rpm) {
  float V_mms = V_rpm * (2.0 * PI * PULLEY_RADIUS) / 60.0;
  // Libérer UNIQUEMENT les capteurs XY avant de bouger (ne pas toucher Z)
  libererCapteursXY();


  targetX = Xn;
  targetY = Yn;


  double dx = targetX - currentX;
  double dy = targetY - currentY;

  float distance = sqrt(dx * dx + dy * dy);
  if (distance < 0.001) {
    Serial.println("Distance nulle — Deja sur zone.");
    return;
  }

  float t = distance / V_mms;
  updateTargetAngles();

  double deltaAngle1 = targetAngle1 - currentAngle1;
  double deltaAngle2 = targetAngle2 - currentAngle2;

  long targetSteps1 = (long)(targetAngle1 * stepsPerRevolution / 360.0);
  long targetSteps2 = (long)(targetAngle2 * stepsPerRevolution / 360.0);

  long stepsToMove1 = targetSteps1 - currentSteps1;
  long stepsToMove2 = targetSteps2 - currentSteps2;

  digitalWrite(dirPin1, (stepsToMove1 >= 0) ? HIGH : LOW);
  digitalWrite(dirPin2, (stepsToMove2 >= 0) ? HIGH : LOW);
  delayMicroseconds(5);

  long absMove1 = abs(stepsToMove1);
  long absMove2 = abs(stepsToMove2);

  long stepDelay1 = (absMove1 > 0) ? (long)((t / (float)absMove1) * 1000000.0) : 0;
  long stepDelay2 = (absMove2 > 0) ? (long)((t / (float)absMove2) * 1000000.0) : 0;



  int  initialSensor1  = digitalRead(sensorPin1);
  int  initialSensor2  = digitalRead(sensorPin2);
  bool stoppedBySensor = false;

  long remaining1 = absMove1;
  long remaining2 = absMove2;
  bool m1_actif = (absMove1 > 0);
  bool m2_actif = (absMove2 > 0);

  if (!m1_actif && !m2_actif) return;

  unsigned long previousMicros1 = micros();
  unsigned long previousMicros2 = micros();

  // Profil Trapézoïdal proportionnel basé sur des facteurs (0.6)
  long maxMove = max(absMove1, absMove2);
  
  float startSpeed = 15.0; // mm/s (Jerk de démarrage)
  
  // Facteurs demandés pour l'accélération et la décélération
  float facteurAccel = 0.6;
  float facteurDecel = 0.6;
  
  long accelSteps = (long)(maxMove * facteurAccel);
  long decelSteps = (long)(maxMove * facteurDecel);
  
  // Si la somme des facteurs dépasse 100% du mouvement (ex: 0.6 + 0.6 = 1.2)
  // on normalise pour obtenir un profil triangulaire parfait (0.5 et 0.5)
  if (accelSteps + decelSteps > maxMove) {
      float scale = (float)maxMove / (accelSteps + decelSteps);
      accelSteps = (long)(accelSteps * scale);
      decelSteps = (long)(decelSteps * scale);
  }
  
  // Si la vitesse cible est trop faible, pas besoin de rampe
  if (V_mms <= startSpeed) {
      accelSteps = 0;
      decelSteps = 0;
  }

  float currentSpeed = (accelSteps > 0) ? startSpeed : V_mms;
  float speedFactor = V_mms / currentSpeed;
  long currentDelay1 = (long)(stepDelay1 * speedFactor);
  long currentDelay2 = (long)(stepDelay2 * speedFactor);

  while (m1_actif || m2_actif) {
    unsigned long currentMicros = micros();

    // Protection collision pendant exécution XY
    if (digitalRead(sensorPin1) != initialSensor1 || digitalRead(sensorPin2) != initialSensor2) {
      m1_actif = false; m2_actif = false;
      stoppedBySensor = true;
      break;
    }

    // Gestion moteur 1
    bool stepTaken = false;

    if (m1_actif && (currentMicros - previousMicros1 >= (unsigned long)currentDelay1)) {
      previousMicros1 += currentDelay1; 
      digitalWrite(stepPin1, HIGH);
      delayMicroseconds(2); 
      digitalWrite(stepPin1, LOW);
      
      if (stepsToMove1 >= 0) currentSteps1++; else currentSteps1--;
      remaining1--;
      if (remaining1 <= 0) m1_actif = false;
      stepTaken = true;
    }

    // Gestion moteur 2
    if (m2_actif && (currentMicros - previousMicros2 >= (unsigned long)currentDelay2)) {
      previousMicros2 += currentDelay2; 
      digitalWrite(stepPin2, HIGH);
      delayMicroseconds(2); 
      digitalWrite(stepPin2, LOW);
      
      if (stepsToMove2 >= 0) currentSteps2++; else currentSteps2--;
      remaining2--;
      if (remaining2 <= 0) m2_actif = false;
      stepTaken = true;
    }

    // Mise à jour du profil de vitesse dynamique
    if (stepTaken && (accelSteps > 0 || decelSteps > 0)) {
      long currentStep = maxMove - max(remaining1, remaining2);
      
      if (currentStep <= accelSteps) {
        // Accélération : augmentation linéaire de la vitesse
        currentSpeed = startSpeed + (V_mms - startSpeed) * ((float)currentStep / accelSteps);
        speedFactor = V_mms / currentSpeed;
        currentDelay1 = (long)(stepDelay1 * speedFactor);
        currentDelay2 = (long)(stepDelay2 * speedFactor);
      } else if (currentStep >= maxMove - decelSteps) {
        // Décélération : diminution linéaire de la vitesse
        long decelStep = currentStep - (maxMove - decelSteps);
        currentSpeed = V_mms - (V_mms - startSpeed) * ((float)decelStep / decelSteps);
        if (currentSpeed < startSpeed) currentSpeed = startSpeed;
        speedFactor = V_mms / currentSpeed;
        currentDelay1 = (long)(stepDelay1 * speedFactor);
        currentDelay2 = (long)(stepDelay2 * speedFactor);
      } else {
        // Vitesse de croisière atteinte
        currentDelay1 = stepDelay1;
        currentDelay2 = stepDelay2;
      }
    }
  }

  if (stoppedBySensor) {
    Serial.println("ARRET INTERROMPU : Capteur percute en trajectoire XY !");
  } else {
    currentX = targetX; currentY = targetY;
    currentAngle1 = targetAngle1; currentAngle2 = targetAngle2;
    Serial.print("Position atteinte : X="); Serial.print(currentX,2);
    Serial.print(" mm | Y="); Serial.println(currentY,2);
  }
}