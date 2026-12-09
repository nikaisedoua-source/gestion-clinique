#!/usr/bin/env python3
"""Prototype local uniquement. Données fictives; aucune authentification."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import sqlite3,json,uuid,datetime,urllib.parse,base64,hashlib,struct,threading,os
ROOT=Path(__file__).resolve().parent; DB=ROOT/'clinic-demo.sqlite3'; WEB=ROOT/'static'
WS_CLIENTS=set(); WS_LOCK=threading.Lock()
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def db():
 c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def init():
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS patients(id TEXT PRIMARY KEY,record_no TEXT UNIQUE NOT NULL,first_name TEXT NOT NULL,middle_name TEXT DEFAULT '',last_name TEXT NOT NULL,birth_date TEXT DEFAULT '',phone TEXT DEFAULT '',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS visits(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),status TEXT NOT NULL DEFAULT 'Ouverte',reason TEXT DEFAULT '',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),department TEXT NOT NULL,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'Enregistré',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,patient_id TEXT,action TEXT NOT NULL,created_at TEXT NOT NULL);''')
  if not c.execute('SELECT 1 FROM patients LIMIT 1').fetchone():
   for no,fn,mn,ln,dob in [('DEMO-000001','Amina','Démo','Exemple','1990-04-12'),('DEMO-000002','Jean','Patient','Fictif','1984-09-22')]:
    pid=str(uuid.uuid4()); vid=str(uuid.uuid4()); c.execute('INSERT INTO patients VALUES(?,?,?,?,?,?,?,?)',(pid,no,fn,mn,ln,dob,'000 000 000',now())); c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)',(vid,pid,'Visite fictive',now())); c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),pid,vid,'Accueil','Visite','Dossier de démonstration','Données entièrement fictives.','Enregistré',now()))
def audit(c,pid,action): c.execute('INSERT INTO audit VALUES(?,?,?,?)',(str(uuid.uuid4()),pid,action,now()))
def frame(payload,opcode=1):
 n=len(payload); head=bytes([0x80|opcode])
 if n<126: head+=bytes([n])
 elif n<65536: head+=bytes([126])+struct.pack('!H',n)
 else: head+=bytes([127])+struct.pack('!Q',n)
 return head+payload
def send_ws(sock,payload): sock.sendall(frame(payload.encode('utf-8')))
def broadcast_later(obj): threading.Timer(.1,broadcast,args=(obj,)).start()
def broadcast(obj):
 msg=json.dumps(obj,ensure_ascii=False)
 with WS_LOCK: clients=list(WS_CLIENTS)
 for sock in clients:
  try: send_ws(sock,msg)
  except OSError:
   with WS_LOCK: WS_CLIENTS.discard(sock)
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw): super().__init__(*a,directory=str(WEB),**kw)
 def log_message(self,*a): pass
 def js(self,o,status=200):
  b=json.dumps(o,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def body(self): return json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or b'{}')
 def ws(self):
  key=self.headers.get('Sec-WebSocket-Key')
  if not key:return self.send_error(400,'WebSocket key missing')
  accept=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
  self.send_response(101,'Switching Protocols'); self.send_header('Upgrade','websocket'); self.send_header('Connection','Upgrade'); self.send_header('Sec-WebSocket-Accept',accept); self.end_headers(); self.wfile.flush()
  sock=self.connection
  with WS_LOCK: WS_CLIENTS.add(sock)
  try:
   send_ws(sock,json.dumps({'type':'connected','clients':len(WS_CLIENTS)}))
   while True:
    h=self.rfile.read(2)
    if len(h)<2:break
    n=h[1]&127
    if n==126:
     b=self.rfile.read(2)
     if len(b)<2:break
     n=struct.unpack('!H',b)[0]
    elif n==127:
     b=self.rfile.read(8)
     if len(b)<8:break
     n=struct.unpack('!Q',b)[0]
    if n>65536:break
    mask=self.rfile.read(4) if h[1]&128 else b''; data=self.rfile.read(n)
    if len(data)<n:break
    if mask:data=bytes(v^mask[i%4] for i,v in enumerate(data))
    op=h[0]&15
    if op==8:break
    if op==9:sock.sendall(frame(data,10))
  except (OSError,ConnectionError):pass
  finally:
   with WS_LOCK:WS_CLIENTS.discard(sock)
 def do_GET(self):
  u=urllib.parse.urlparse(self.path)
  if u.path=='/ws' and self.headers.get('Upgrade','').lower()=='websocket':return self.ws()
  if u.path=='/api/health':return self.js({'ok':True,'demo_only':True,'websocket':True})
  if u.path=='/api/summary':
   with db() as c:return self.js({'patients':c.execute('SELECT count(*) FROM patients').fetchone()[0],'open_visits':c.execute("SELECT count(*) FROM visits WHERE status='Ouverte'").fetchone()[0],'records_today':c.execute("SELECT count(*) FROM records WHERE date(created_at)=date('now','localtime')").fetchone()[0]})
  if u.path=='/api/patients':
   q=urllib.parse.parse_qs(u.query).get('q',[''])[0]
   with db() as c:r=c.execute('SELECT * FROM patients WHERE record_no LIKE ? OR first_name LIKE ? OR last_name LIKE ? ORDER BY last_name,first_name LIMIT 50',(f'%{q}%',)*3).fetchall()
   return self.js([dict(x) for x in r])
  if u.path.startswith('/api/patient/'):
   pid=u.path.rsplit('/',1)[-1]
   with db() as c:
    p=c.execute('SELECT * FROM patients WHERE id=?',(pid,)).fetchone()
    if not p:return self.js({'error':'Patient introuvable'},404)
    v=c.execute('SELECT * FROM visits WHERE patient_id=? ORDER BY created_at DESC',(pid,)).fetchall(); r=c.execute('SELECT * FROM records WHERE patient_id=? ORDER BY created_at DESC',(pid,)).fetchall(); audit(c,pid,'consultation_dossier')
   return self.js({'patient':dict(p),'visits':[dict(x) for x in v],'records':[dict(x) for x in r]})
  return super().do_GET()
 def do_POST(self):
  try:d=self.body()
  except Exception:return self.js({'error':'JSON invalide'},400)
  try:
   if self.path=='/api/patients':
    fn=str(d.get('first_name','')).strip(); ln=str(d.get('last_name','')).strip()
    if not fn or not ln:return self.js({'error':'Prénom et nom obligatoires'},400)
    with db() as c:
     c.execute('BEGIN IMMEDIATE'); n=c.execute('SELECT count(*) FROM patients').fetchone()[0]+1; ini=''.join(x[0] for x in (fn+' '+ln).split()).upper()[:2]; no=f'{n:06d}{ini}'; pid=str(uuid.uuid4()); c.execute('INSERT INTO patients VALUES(?,?,?,?,?,?,?,?)',(pid,no,fn,str(d.get('middle_name','')).strip(),ln,str(d.get('birth_date','')),str(d.get('phone','')),now())); audit(c,pid,'creation_patient')
    broadcast_later({'type':'patient_created','patient_id':pid}); return self.js({'id':pid,'record_no':no},201)
   if self.path in ('/api/visits','/api/records'):
    pid=str(d.get('patient_id',''))
    with db() as c:
     if not c.execute('SELECT 1 FROM patients WHERE id=?',(pid,)).fetchone():return self.js({'error':'Patient introuvable'},404)
     if self.path=='/api/visits':
      vid=str(uuid.uuid4()); c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)',(vid,pid,str(d.get('reason','')),now())); audit(c,pid,'ouverture_visite'); broadcast_later({'type':'visit_created','patient_id':pid}); return self.js({'id':vid},201)
     dep=str(d.get('department','')); title=str(d.get('title','')).strip()
     if dep not in ('Accueil','Caisse','Médecin','Laboratoire') or not title:return self.js({'error':'Service et titre obligatoires'},400)
     v=c.execute("SELECT id FROM visits WHERE patient_id=? AND status='Ouverte' ORDER BY created_at DESC LIMIT 1",(pid,)).fetchone(); rid=str(uuid.uuid4()); c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)',(rid,pid,v['id'] if v else None,dep,str(d.get('kind','Note')),title,str(d.get('body','')),str(d.get('status','Enregistré')),now())); audit(c,pid,'ajout_'+dep.lower()); broadcast_later({'type':'record_added','patient_id':pid,'department':dep}); return self.js({'id':rid},201)
   return self.js({'error':'Route inconnue'},404)
  except sqlite3.IntegrityError:return self.js({'error':'Conflit de données'},409)
  except Exception:return self.js({'error':'Erreur interne'},500)
def main():
 init(); host=os.getenv('CLINIC_HOST','127.0.0.1'); s=ThreadingHTTPServer((host,8765),H); print(f'Démo locale http://{host}:8765 — données fictives uniquement; LAN via CLINIC_HOST=0.0.0.0')
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 s.server_close()
if __name__=='__main__':main()
