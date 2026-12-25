import urllib.request
import json
import traceback

def test():
    try:
        url = "http://127.0.0.1:8001/api/jog"
        data = json.dumps({"axis": "X", "dist": 1.0, "speed": 40.0}).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(req) as f:
            res = f.read()
            print("HTTP STATUS:", f.status)
            print("RESPONSE:", res.decode('utf-8'))
    except urllib.error.HTTPError as e:
        print("HTTP ERROR:", e.code)
        print("ERROR BODY:", e.read().decode('utf-8'))
    except Exception as e:
        print("EXCEPTION:")
        traceback.print_exc()

if __name__ == "__main__":
    test()
