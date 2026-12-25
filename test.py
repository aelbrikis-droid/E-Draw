import urllib.request, json
req = urllib.request.Request('http://127.0.0.1:8000/api/jog', data=json.dumps({"axis":"X","dist":10,"speed":40}).encode('utf-8'), headers={'Content-Type': 'application/json'})
try:
    print(urllib.request.urlopen(req).read().decode())
except urllib.error.HTTPError as e:
    print(f'HTTP Error {e.code}')
    print(e.read().decode())
