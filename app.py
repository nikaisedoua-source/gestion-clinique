#!/usr/bin/env python3
"""Application locale en préparation. Ne pas utiliser avec des données réelles avant validation complète."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
import sqlite3,json,uuid,datetime,urllib.parse,base64,hashlib,struct,threading,os,hmac,ssl,sys,getpass
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parent; DB=ROOT/'clinic-demo.sqlite3'; WEB=ROOT/'static'
ROLES=('admin','reception','cashier','clinician','lab_technician','lab_verifier')
DEPT_ROLE={'Accueil':{'admin','reception'},'Caisse':{'admin','cashier'},'Médecin':{'admin','clinician'},'Laboratoire':{'admin','lab_technician','lab_verifier'}}
WS_CLIENTS=set(); WS_LOCK=threading.Lock(); LOGIN_FAILS={}; FAIL_LOCK=threading.Lock(); ITERATIONS=310000; SESSION_HOURS=8

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
@contextmanager
def db():
 c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
 try:
  yield c; c.commit()
 except Exception:
  c.rollback(); raise
 finally:c.close()
def init():
 os.umask(0o077)
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS patients(id TEXT PRIMARY KEY,record_no TEXT UNIQUE NOT NULL,first_name TEXT NOT NULL,middle_name TEXT DEFAULT '',last_name TEXT NOT NULL,birth_date TEXT DEFAULT '',phone TEXT DEFAULT '',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS visits(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),status TEXT NOT NULL DEFAULT 'Ouverte',reason TEXT DEFAULT '',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),department TEXT NOT NULL,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'Enregistré',created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,patient_id TEXT,action TEXT NOT NULL,created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires_at TEXT NOT NULL,created_at TEXT NOT NULL);''')
  cols={x['name'] for x in c.execute('PRAGMA table_info(audit)')}
  if 'actor_id' not in cols:c.execute('ALTER TABLE audit ADD COLUMN actor_id TEXT')
  if not c.execute('SELECT 1 FROM patients LIMIT 1').fetchone():
   for no,fn,mn,ln,dob in [('DEMO-000001','Amina','Démo','Exemple','1990-04-12'),('DEMO-000002','Jean','Patient','Fictif','1984-09-22')]:
    pid=str(uuid.uuid4()); vid=str(uuid.uuid4()); c.execute('INSERT INTO patients VALUES(?,?,?,?,?,?,?,?)',(pid,no,fn,mn,ln,dob,'000 000 000',now())); c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)',(vid,pid,'Visite fictive',now())); c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),pid,vid,'Accueil','Visite','Dossier de démonstration','Données entièrement fictives.','Enregistré',now()))
 if DB.exists():os.chmod(DB,0o600)
def password_hash(pw,salt=None):
 salt=salt or os.urandom(16); rounds=ITERATIONS; dk=hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,rounds); return f'pbkdf2_sha256${rounds}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}'
def password_ok(pw,stored):
 try:
  _,r,s,d=stored.split('$'); got=hashlib.pbkdf2_hmac('sha256',pw.encode(),base64.b64decode(s),int(r)); return hmac.compare_digest(got,base64.b64decode(d))
 except Exception:return False
def create_user_cli(username,role):
 if role not in ROLES:raise SystemExit('Rôle inconnu: '+', '.join(ROLES))
 p=getpass.getpass('Mot de passe (16 caractères minimum) : '); q=getpass.getpass('Confirmer : ')
 if len(p)<16 or p!=q:raise SystemExit('Mot de passe trop court ou confirmation différente.')
 with db() as c:c.execute('INSERT INTO users(id,username,password_hash,role,created_at) VALUES(?,?,?,?,?)',(str(uuid.uuid4()),username.strip().lower(),password_hash(p),role,now()))
 print(f'Compte {username} créé avec le rôle {role}.')
def audit(c,pid,action,actor):c.execute('INSERT INTO audit(id,patient_id,action,created_at,actor_id) VALUES(?,?,?,?,?)',(str(uuid.uuid4()),pid,action,now(),actor))
def session_for(handler):
 try:
  jar=SimpleCookie(); jar.load(handler.headers.get('Cookie','')); raw=jar['clinic_session'].value
  with db() as c:return c.execute('SELECT s.*,u.username,u.role,u.active FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>? AND u.active=1',(hashlib.sha256(raw.encode()).hexdigest(),now())).fetchone()
 except Exception:return None
def same_origin(h):
 origin=h.headers.get('Origin')
 if not origin:return False
 scheme='https' if getattr(h.server,'is_tls',False) else 'http'
 return origin==f'{scheme}://{h.headers.get("Host","")}'
def frame(payload,opcode=1):
 n=len(payload); head=bytes([0x80|opcode])
 if n<126:head+=bytes([n])
 elif n<65536:head+=bytes([126])+struct.pack('!H',n)
 else:head+=bytes([127])+struct.pack('!Q',n)
 return head+payload
def send_ws(sock,text):sock.sendall(frame(text.encode()))
def broadcast_later():threading.Timer(.1,broadcast).start()
def broadcast():
 msg=json.dumps({'type':'refresh'}); payload=frame(msg.encode())
 with WS_LOCK:clients=list(WS_CLIENTS)
 for s in clients:
  try:s.sendall(payload)
  except OSError:
   with WS_LOCK:WS_CLIENTS.discard(s)
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(WEB),**kw)
 def log_message(self,*a):pass
 def js(self,obj,status=200,extra=None):
  b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)))
  if extra:
   for k,v in extra.items():self.send_header(k,v)
  self.end_headers();self.wfile.write(b)
 def body(self):
  length=int(self.headers.get('Content-Length',0))
  if length>1048576:raise ValueError('Requête trop volumineuse')
  return json.loads(self.rfile.read(length) or b'{}')
 def auth(self,write=False):
  s=session_for(self)
  if not s:self.js({'error':'Connexion requise'},401);return None
  if write:
   if not same_origin(self):self.js({'error':'Origine refusée'},403);return None
   if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s['csrf']):self.js({'error':'Jeton CSRF invalide'},403);return None
  return s
 def permitted(self,s,roles):
  if s['role'] not in roles:self.js({'error':'Action non autorisée pour ce rôle'},403);return False
  return True
 def ws(self):
  s=session_for(self)
  if not s or not same_origin(self):return self.send_error(403,'Session or origin refused')
  key=self.headers.get('Sec-WebSocket-Key')
  if not key:return self.send_error(400,'WebSocket key missing')
  accept=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
  self.send_response(101,'Switching Protocols');self.send_header('Upgrade','websocket');self.send_header('Connection','Upgrade');self.send_header('Sec-WebSocket-Accept',accept);self.end_headers();self.wfile.flush();sock=self.connection
  with WS_LOCK:WS_CLIENTS.add(sock)
  try:
   send_ws(sock,json.dumps({'type':'connected'}))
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
    mask=self.rfile.read(4) if h[1]&128 else b'';data=self.rfile.read(n)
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
  if u.path=='/api/health':return self.js({'ok':True,'local_only_default':True})
  if u.path=='/ws' and self.headers.get('Upgrade','').lower()=='websocket':return self.ws()
  if u.path=='/api/me':
   s=session_for(self)
   if not s:return self.js({'error':'Connexion requise'},401)
   return self.js({'username':s['username'],'role':s['role'],'csrf':s['csrf']})
  if not u.path.startswith('/api/'):return super().do_GET()
  s=self.auth()
  if not s:return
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
    v=c.execute('SELECT * FROM visits WHERE patient_id=? ORDER BY created_at DESC',(pid,)).fetchall();r=c.execute('SELECT * FROM records WHERE patient_id=? ORDER BY created_at DESC',(pid,)).fetchall();audit(c,pid,'consultation_dossier',s['user_id'])
   allowed={'admin','clinician'}
   visible=[dict(x) for x in r if s['role'] in allowed or s['role'] in DEPT_ROLE.get(x['department'],set())]
   return self.js({'patient':dict(p),'visits':[dict(x) for x in v],'records':visible})
  return self.js({'error':'Route inconnue'},404)
 def do_POST(self):
  try:d=self.body()
  except Exception:return self.js({'error':'JSON invalide'},400)
  if self.path=='/api/login':
   if not same_origin(self):return self.js({'error':'Origine refusée'},403)
   ip=self.client_address[0];t=datetime.datetime.now().timestamp()
   with FAIL_LOCK:
    count,until=LOGIN_FAILS.get(ip,(0,0))
    if until>t:return self.js({'error':'Trop de tentatives; réessayez plus tard.'},429)
   username=str(d.get('username','')).strip().lower();pw=str(d.get('password',''))
   with db() as c:u=c.execute('SELECT * FROM users WHERE username=? AND active=1',(username,)).fetchone()
   if not u or not password_ok(pw,u['password_hash']):
    with FAIL_LOCK:
     count,until=LOGIN_FAILS.get(ip,(0,0));count+=1;LOGIN_FAILS[ip]=(0,t+900) if count>=5 else (count,0)
    return self.js({'error':'Identifiants invalides'},401)
   with FAIL_LOCK:LOGIN_FAILS.pop(ip,None)
   raw=base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('=');csrf=base64.urlsafe_b64encode(os.urandom(24)).decode().rstrip('=');expires=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=SESSION_HOURS)).isoformat(timespec='seconds')
   with db() as c:c.execute('INSERT INTO sessions VALUES(?,?,?,?,?)',(hashlib.sha256(raw.encode()).hexdigest(),u['id'],csrf,expires,now()));audit(c,None,'connexion',u['id'])
   secure='; Secure' if getattr(self.server,'is_tls',False) else ''
   return self.js({'username':u['username'],'role':u['role'],'csrf':csrf},200,{'Set-Cookie':f'clinic_session={raw}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_HOURS*3600}{secure}'})
  s=self.auth(write=True)
  if not s:return
  if self.path=='/api/logout':
   jar=SimpleCookie();jar.load(self.headers.get('Cookie',''));raw=jar['clinic_session'].value if 'clinic_session' in jar else ''
   with db() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(raw.encode()).hexdigest(),));audit(c,None,'deconnexion',s['user_id'])
   return self.js({'ok':True},200,{'Set-Cookie':'clinic_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})
  if self.path=='/api/patients':
   if not self.permitted(s,{'admin','reception','clinician'}):return
   fn=str(d.get('first_name','')).strip();ln=str(d.get('last_name','')).strip()
   if not fn or not ln:return self.js({'error':'Prénom et nom obligatoires'},400)
   with db() as c:
    c.execute('BEGIN IMMEDIATE');n=c.execute('SELECT count(*) FROM patients').fetchone()[0]+1;ini=''.join(x[0] for x in (fn+' '+ln).split()).upper()[:2];no=f'{n:06d}{ini}';pid=str(uuid.uuid4());c.execute('INSERT INTO patients VALUES(?,?,?,?,?,?,?,?)',(pid,no,fn,str(d.get('middle_name','')).strip(),ln,str(d.get('birth_date','')),str(d.get('phone','')),now()));audit(c,pid,'creation_patient',s['user_id'])
   broadcast_later();return self.js({'id':pid,'record_no':no},201)
  if self.path in ('/api/visits','/api/records'):
   pid=str(d.get('patient_id',''))
   with db() as c:
    if not c.execute('SELECT 1 FROM patients WHERE id=?',(pid,)).fetchone():return self.js({'error':'Patient introuvable'},404)
    if self.path=='/api/visits':
     if not self.permitted(s,{'admin','reception','clinician'}):return
     vid=str(uuid.uuid4());c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)',(vid,pid,str(d.get('reason','')),now()));audit(c,pid,'ouverture_visite',s['user_id']);broadcast_later();return self.js({'id':vid},201)
    dep=str(d.get('department',''));title=str(d.get('title','')).strip()
    if dep not in DEPT_ROLE:return self.js({'error':'Service invalide'},400)
    if not self.permitted(s,DEPT_ROLE[dep]):return
    if not title:return self.js({'error':'Titre obligatoire'},400)
    v=c.execute("SELECT id FROM visits WHERE patient_id=? AND status='Ouverte' ORDER BY created_at DESC LIMIT 1",(pid,)).fetchone();rid=str(uuid.uuid4());c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)',(rid,pid,v['id'] if v else None,dep,str(d.get('kind','Note')),title,str(d.get('body','')),str(d.get('status','Enregistré')),now()));audit(c,pid,'ajout_'+dep.lower(),s['user_id'])
   broadcast_later();return self.js({'id':rid},201)
  return self.js({'error':'Route inconnue'},404)
def main():
 init()
 if len(sys.argv)>1:
  if len(sys.argv)==4 and sys.argv[1]=='--create-user':return create_user_cli(sys.argv[2],sys.argv[3])
  raise SystemExit('Usage: python3 app.py [--create-user NOM '+ '|'.join(ROLES)+']')
 host=os.getenv('CLINIC_HOST','127.0.0.1');cert=os.getenv('CLINIC_TLS_CERT');key=os.getenv('CLINIC_TLS_KEY');tls=bool(cert and key)
 if host not in ('127.0.0.1','localhost','::1') and not tls:raise SystemExit('Refus de démarrer sur le réseau sans TLS. Configurez CLINIC_TLS_CERT et CLINIC_TLS_KEY.')
 s=ThreadingHTTPServer((host,8765),H);s.is_tls=tls
 if tls:
  ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key);s.socket=ctx.wrap_socket(s.socket,server_side=True)
 print(f'Application clinique locale sur {host}:8765; TLS={tls}. Créez un compte avec --create-user.')
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 s.server_close()
if __name__=='__main__':main()
