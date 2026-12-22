import base64,io,zipfile,sys,os,json,gzip,re,time,secrets,threading,subprocess,urllib.request as net,urllib.error as err,http.server as http,webbrowser,sqlite3,socket
from pathlib import Path
base=Path(__file__).resolve().parent
os.chdir(base)
fonts,designs=json.loads(Path('art.json').read_bytes())
page=Path('index.html').read_bytes().replace(b'__ART__',Path('art.json').read_bytes())
def k(x):return dict(a=0,k=x)
def anim(a,b):
 return dict(a=1,k=[dict(t=i*60,s=x,e=y,i={'x':[.58],'y':[1]},o={'x':[.42],'y':[0]}) for i,(x,y) in enumerate([(a,b),(b,a)])]+[dict(t=120,s=a)])
font=fonts[0][2]
def render(n,d,c,m):
 _,(x,y,w,h),parts=designs[d]
 f,size,dy,g=bytes.fromhex(c[18:])
 _,cap,F=fonts[f]
 width=sum(F[a][0] for a in n)
 sc=min(w/width,h/cap)*size/100
 x-=width*sc/2;y+=dy-15+cap*sc/2
 glyph=[]
 for a in n:
  adv,lines=F[a]
  for closed,*pts in lines:
   glyph.append([True,*[[x+v*sc if i%2==0 else y-v*sc for i,v in enumerate(pt)] for pt in pts]])
  x+=adv*sc
 colors=[[v/255 for v in bytes.fromhex(c[i:i+6])] for i in (0,6,12)]
 colors=[[sum(v*w for v,w in zip(rgb,(.299,.587,.114)))]*3 for rgb in colors]
 def group(lines,fill,stroke,sw,mot,X,Y):
  shapes=[]
  for closed,*pts in lines:
   if len(pts)<2:continue
   v=[];it=[];out=[]
   for pt in pts:
    a,b=pt[-2:];di=[0,0]
    if len(pt)==6:
     out[-1]=[round(pt[j]-v[-1][j],3) for j in range(2)]
     di=[round(pt[j+2]-pt[j+4],3) for j in range(2)]
    v.append([round(a,3),round(b,3)]);it.append(di);out.append([0,0])
   shapes.append(dict(ty='sh',ks=k(dict(v=v,i=it,o=out,c=closed))))
  for idx,t in [(fill,'fl'),(stroke,'st')]:
   if isinstance(idx,str):
    rgb=idx[1:]
    if len(rgb)==3:rgb=''.join(v*2 for v in rgb)
    colors.append([v/255 for v in bytes.fromhex(rgb)]);idx=len(colors)-1
   if idx<0:continue
   prop=dict(ty=t,c=k(colors[idx]+[1]),o=k(100),r=1)
   if idx>=3 and d<300:
    values=[]
    for j,factor in enumerate([1.16,.83,1.12,.73,1]):values.extend([j/4]+[min(1,round(colors[idx][0]*factor,4))]*3)
    prop=dict(ty='g'+t[0],t=1,s=k([20,8]),e=k([53,68]),g=dict(p=5,k=k(values)),o=k(100),r=1)
   if g and idx==0:
    prop=dict(ty='g'+t[0],t=1,s=k([12,25]),e=k([88,75]),g=dict(p=2,k=k([0]+colors[0]+[1]+colors[1])),o=k(100),r=1)
   if t=='st':prop.update(w=k(sw),lc=2,lj=2,ml=4)
   shapes.append(prop)
  tr=dict(ty='tr',p=k([X,Y]),a=k([X,Y]),s=k([100,100]),r=k(0),o=k(100),sk=k(0),sa=k(0))
  if mot=='tail':tr['r']=anim([-6],[5])
  if mot=='wink':
   tr['s']=dict(a=1,k=[dict(t=t,s=[100,v],e=[100,u],i={'x':[.58],'y':[1]},o={'x':[.42],'y':[0]}) for t,v,u in [(0,100,100),(71,100,6),(77,6,100),(84,100,100)]]+[dict(t=120,s=[100,100])])
  if mot=='spin':tr['r']=anim([0],[180])
  if mot in ('swing','orbit','left','right'):
   z={'left':13,'right':-13,'orbit':6,'swing':12}[mot];tr['r']=anim([-z],[z])
  if mot in ('pop','flash','blink','flame'):
   a,b=[25,25],[105,105]
   if mot=='flash':a,b=b,a
   if mot=='blink':a,b=[100,100],[100,15]
   if mot=='flame':a,b=[100,60],[100,105]
   tr['s']=anim(a,b)
  if mot in ('float','jaw'):tr['p']=anim([X,Y-3],[X,Y+3])
  return dict(ty='gr',it=shapes+[tr])
 ks=dict(o=k(100),p=k([256,256,0]),a=k([50,50,0]),r=k(0),s=k([480,480,100]))
 if m==0:ks['s']=anim([435,435,100],[495,495,100])
 if m==1:ks['r']=anim([-6],[6])
 if m==2:ks['p']=anim([256,239,0],[256,273,0])
 shapes=[group(glyph,0,-1,0,'',50,50)]+[group(*p) for p in reversed(parts)]
 layers=[dict(ty=4,ind=1,ip=0,op=120,st=0,sr=1,ks=ks,shapes=shapes)]
 return gzip.compress(json.dumps(dict(tgs=1,v='5.7.4',fr=60,ip=0,op=120,w=512,h=512,assets=[],layers=layers),separators=(',',':')).encode())
status='Подключение к Telegram…'
active=''
def decode(code):
 raw=base64.urlsafe_b64decode(code+'===')
 m,count=raw[:2]
 n=raw[15+count*2:].decode()
 ids=[int.from_bytes(raw[i:i+2],'big') for i in range(15,15+2*count,2)]
 if not (0<=m<=5 and 1<=count<=20 and len(set(ids))==count and (max(ids)<300 or ids==[65535]) and 1<=len(n)<=12 and all(a in font for a in n)):raise ValueError()
 return dict(n=n,ids=ids,c=raw[2:15].hex(),m=m)
packed=gzip.compress(page,compresslevel=5)
class Server(http.BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path.split('?')[0]!='/':return self.send_error(404)
  body=packed if 'gzip' in self.headers.get('Accept-Encoding','') else page
  self.send_response(200)
  if body is packed:self.send_header('Content-Encoding','gzip')
  self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
OWNER=1681939493
BRAND='Создано @xtystick_bot'
token=os.getenv('BOT_TOKEN') or Path('bot.key').read_text().strip()
url=''
pending=''
def init(path):
 global db,url
 db=sqlite3.connect(path)
 db.executescript("""
 CREATE TABLE IF NOT EXISTS packs(uid INTEGER,title TEXT,link TEXT);
 CREATE TABLE IF NOT EXISTS users(uid INTEGER PRIMARY KEY,seen INTEGER,blocked INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
 CREATE TABLE IF NOT EXISTS totals(uid INTEGER,created INTEGER,items INTEGER);
 """)
 url=get('url',os.getenv('WEBAPP_URL','').strip()).rstrip('/')
def get(k,fallback=''):
 row=db.execute('SELECT v FROM settings WHERE k=?',(k,)).fetchone()
 return row[0] if row else fallback
def put(k,v):
 db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,v));db.commit()
def num(sql,*args):return db.execute(sql,args).fetchone()[0] or 0
def panel(extra='',mid=None):
 day=int(time.time())-86400
 U=num('SELECT count(*) FROM users')
 A=num('SELECT count(*) FROM users WHERE seen>?',day)
 P=num('SELECT count(*) FROM packs')
 E=num('SELECT sum(items) FROM totals')
 B=num('SELECT count(*) FROM users WHERE blocked=1')
 T=num('SELECT count(*) FROM totals WHERE created>?',day)
 paused=get('pause')=='1'
 text=f"✦ XTIC   /   ВЛАДЕЛЕЦ\n\nПользователи   {U}   ·   за сутки {A}\nНаборы   {P}   ·   за сутки {T}\nЭмодзи в наборах   {E}\nЗаблокировано   {B}\n\nРедактор   {url or 'укажи домен BotHost'}\nИнтервал   {get('delay','10')} сек.\nГенерация   {'пауза' if paused else 'включена'}\n\n"+extra
 rows=[[('🌐 Домен Mini App','url'),('⏱ Интервал','delay')],[('📦 Наборы','packs'),('👥 Люди','users')],[('🔒 Блокировка','ban'),('🔓 Разблокировка','free')],[('▶ Включить' if paused else '⏸ Пауза','pause'),('💾 Копия базы','copy')],[('↻ Обновить','home')]]
 kb=dict(inline_keyboard=[[dict(text=t,callback_data=k) for t,k in row] for row in rows])
 args=dict(chat_id=OWNER,text=text,reply_markup=kb,disable_web_page_preview=True)
 if mid:args['message_id']=mid
 try:api('editMessageText' if mid else 'sendMessage',**args)
 except APIError as e:
  if 'not modified' not in str(e):raise
def cb(q):
 global pending
 msg=q.get('message',{})
 if q['from']['id']!=OWNER or msg.get('chat',{}).get('id')!=OWNER:
  return api('answerCallbackQuery',callback_query_id=q['id'],text='Доступ только владельцу')
 api('answerCallbackQuery',callback_query_id=q['id'])
 k=q.get('data');pending='';extra=''
 prompts={'url':'Пришли HTTPS-адрес из BotHost, например https://example.bothost.tech','delay':'Пришли интервал генерации от 0 до 3600 секунд.','ban':'Пришли ID пользователя для блокировки.','free':'Пришли ID пользователя для разблокировки.'}
 if k in prompts:
  pending=k;extra=prompts[k]+'\nОтмена — /admin'
 elif k=='pause':put('pause','0' if get('pause')=='1' else '1')
 elif k=='users':
  extra='Последние пользователи · наборы\n'+'\n'.join(f"{u}  ·  {n}  {'🔒' if blocked else ''}" for u,blocked,n in db.execute('SELECT u.uid,u.blocked,count(p.uid) FROM users u LEFT JOIN packs p ON u.uid=p.uid GROUP BY u.uid ORDER BY u.seen DESC LIMIT 15'))
 elif k=='packs':
  extra='Последние наборы\n'+'\n'.join(f'{u} · {a}\n{l}' for u,a,l in db.execute('SELECT * FROM packs ORDER BY rowid DESC LIMIT 10'))
 elif k=='copy':
  import tempfile
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'xtic.sqlite'
   other=sqlite3.connect(path);db.backup(other);other.close()
   api('sendDocument',{'document':path.read_bytes()},chat_id=OWNER,caption='XTIC · Резервная копия базы',upload_name='xtic.sqlite')
  extra='Копия отправлена в этот чат.'
 panel(extra,msg['message_id'])
def admin_input(t):
 global pending,url
 if t in ['/admin','⚙ Админ-панель','/cancel']:
  pending='';return panel()
 k=pending
 if k=='url':
  v=t.strip().rstrip('/').lower()
  if not re.fullmatch(r'https://(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,30}',v):return say(OWNER,'Нужен адрес вида https://example.bothost.tech без пути. Отмена /admin')
  url=v;put('url',url)
 elif k=='delay':
  if not re.fullmatch('[0-9]{1,4}',t) or int(t)>3600:return say(OWNER,'Введите число от 0 до 3600 или /admin')
  put(k,str(int(t)))
 elif k in ['free','ban']:
  if not re.fullmatch('[1-9][0-9]{0,15}',t) or int(t)==OWNER:return say(OWNER,'Введите ID другого пользователя или /admin')
  db.execute('INSERT OR IGNORE INTO users(uid,seen) VALUES(?,0)',(int(t),))
  db.execute('UPDATE users SET blocked=? WHERE uid=?',(int(k=='ban'),int(t)));db.commit()
 pending=''
 say(OWNER,'✓ Сохранено. Для обновления клавиатуры — /start')
 panel()
class APIError(Exception):pass
def api(method,files=None,upload_name='',**args):
 boundary=secrets.token_hex(16)
 data=bytearray()
 for name,value in args.items():
  if not isinstance(value,str):value=json.dumps(value,ensure_ascii=False)
  data.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
 for name,value in (files or {}).items():
  filename=upload_name or name+'.tgs'
  mime='application/octet-stream' if upload_name else 'application/x-tgsticker'
  data.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode()+value+b'\r\n')
 data.extend(f'--{boundary}--\r\n'.encode())
 req=net.Request('https://api.telegram.org/bot'+token+'/'+method,bytes(data),{'Content-Type':'multipart/form-data; boundary='+boundary})
 try:
  with net.urlopen(req,timeout=44 if method=='getUpdates' else 15) as response:return json.load(response)['result']
 except err.HTTPError as e:
  try:desc=json.loads(e.read()).get('description','')
  except Exception:desc=''
  raise APIError(str(e.code)+' '+desc.replace(token,'***')) from None
def say(uid,text):
 keys=([[dict(text='✦ Открыть мини-приложение',web_app=dict(url=url))]] if url else [])+[['Мои наборы','Помощь']]
 if uid==OWNER:keys.append(['⚙ Админ-панель'])
 api('sendMessage',chat_id=uid,text=text,reply_markup=dict(keyboard=keys,resize_keyboard=True,is_persistent=True))
def produce(n,ids,c,m):
 if ids==[65535]:return {'letter'+str(k+1):render(a,89,c,(m+k)%3) for k,a in enumerate(n.replace(' ',''))}
 return {'e'+str(i):render(n,i,c,m%3) for i in ids}
waiting={}
def overlay(raw,label):
 with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:data=json.loads(stream.read(2000001))
 if data['w']!=512 or data['h']!=512 or data.get('assets') or not 0<data['op']<=180 or any(l['ty'] not in (3,4) for l in data['layers']):raise ValueError()
 layer=json.loads(gzip.decompress(render(label,90,'ffffffcccccc10101000640f00',0)))['layers'][0]
 layer.update(ind=max([0]+[l['ind'] for l in data['layers']])+1,op=data['op'])
 layer['ks'].update(p=k([256,424,0]),s=k([185,185,100]))
 data['layers'].insert(0,layer)
 result=gzip.compress(json.dumps(data,separators=(',',':')).encode())
 if len(result)>65536:raise ValueError()
 return result
def handle(msg):
 if msg['chat']['type']!='private' or msg['from'].get('is_bot'):return
 uid=msg['from']['id']
 t=msg.get('text','').strip()
 db.execute('INSERT INTO users(uid,seen) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET seen=excluded.seen',(uid,int(time.time())));db.commit()
 if uid==OWNER and (t in ['/admin','⚙ Админ-панель','/cancel'] or (pending and not t.startswith('/'))):return admin_input(t)
 if t in ['/admin','⚙ Админ-панель']:return say(uid,'Только для владельца.')
 if num('SELECT blocked FROM users WHERE uid=?',uid):return say(uid,'Доступ ограничен.')
 if uid!=OWNER and get('pause')=='1' and t not in ['/sets','Мои наборы']:return say(uid,'Генерация на паузе. Попробуй позже.')
 if t=='/template':
  waiting[uid]=time.time()+600
  return say(uid,'Отправь в течение 10 минут свой TGS с ником в подписи или анимированный стикер. Без подписи добавлю XTIC.')
 file=msg.get('document') or msg.get('sticker')
 if file and waiting.get(uid,0)>time.time():
  label=msg.get('caption','XTIC').strip()
  try:
   if not 1<=len(label)<=12 or not all(a in font for a in label) or file.get('file_size',0)>65536:raise ValueError()
   path=api('getFile',file_id=file['file_id'])['file_path']
   with net.urlopen('https://api.telegram.org/file/bot'+token+'/'+path,timeout=12) as res:result=overlay(res.read(65537),label)
  except Exception:return say(uid,'Нужен простой векторный TGS до 64 КБ, 512 × 512 и ник до 12 символов.')
  waiting.pop(uid,None)
  return api('sendDocument',{'document':result},chat_id=uid,caption=BRAND)
 if t.startswith('/start e') or t.startswith('/emoji '):
  try:msg['web_app_data']={'data':json.dumps(decode(t[8:] if t.startswith('/start e') else t[7:]))}
  except Exception:return say(uid,'Открой редактор и повтори выбор.')
 if t.startswith('/start ') and 'web_app_data' not in msg:t='/start'
 if t in ['/start','/help','Помощь']:
  return say(uid,'✦ XTIC\n\nОткрой конструктор, введи ник и выбери до 20 эмодзи или стикеров. Готовый набор придёт сюда.\n\nМожно просто отправить ник в чат — получишь три анимации. Доступно 1–12 символов.\n\n/template — добавить ник на свой TGS\n/sets — мои наборы\n/start — обновить кнопку'+('' if url else '\n\nРедактор пока не настроен. Можно отправить ник в чат.'))
 if t in ['/sets','Мои наборы']:
  rows=db.execute('SELECT title,link FROM packs WHERE uid=? ORDER BY rowid DESC LIMIT 15',(uid,)).fetchall()
  return say(uid,'Последние наборы\n\n'+'\n\n'.join(a+' · '+b for a,b in rows) if rows else 'Пока нет наборов. Отправь свой ник.')
 try:
  obj=json.loads(msg['web_app_data']['data']) if 'web_app_data' in msg else dict(n=t,ids=[96,1,97],c='ffffffcccccc10101000640f00',m=0)
  n=obj['n'].strip();ids=obj['ids'];c=obj['c'];m=obj['m']
  if not (1<=len(n)<=12 and all(a in font for a in n) and isinstance(ids,list) and 1<=len(ids)<=20 and (ids==[65535] or all(type(i)==int and 0<=i<len(designs) for i in ids)) and len(ids)==len(set(ids)) and re.fullmatch('[a-fA-F0-9]{18}0[0-5][0-9a-f]{4}0[01]',c) and type(m)==int and m in range(6)):raise ValueError()
 except (KeyError,AttributeError,TypeError,ValueError):
  return say(uid,'Проверь ник. Разрешены 1–12 символов, русские и английские буквы, цифры и @ . _ - + ! # $ &')
 delay=int(get('delay','10'))
 if time.time()-recent.get(uid,0)<delay:return say(uid,f'Интервал между наборами — {delay} сек.')
 recent[uid]=time.time()
 files=produce(n,ids,c,m)
 stickers=[dict(sticker='attach://'+a,format='animated',emoji_list=['✨']) for a in files]
 name='xtic'+secrets.token_hex(7)+'_by_'+bot
 try:
  api('createNewStickerSet',files,user_id=uid,name=name,title=n+' · '+BRAND,sticker_type='custom_emoji' if m<3 else 'regular',stickers=stickers)
 except APIError as ex:
  print('Набор:',ex)
  say(uid,'Telegram отклонил набор. Отправляю исходники TGS.\n'+str(ex)[:180])
  for a,b in files.items():api('sendDocument',{'document':b},chat_id=uid,caption=BRAND)
  return
 link=('https://t.me/addemoji/' if m<3 else 'https://t.me/addstickers/')+name
 db.execute('INSERT INTO totals VALUES(?,?,?)',(uid,int(time.time()),len(files)))
 db.execute('INSERT INTO packs VALUES(?,?,?)',(uid,n,link));db.commit()
 say(uid,'Готово ✦ '+n+'  ·  '+str(len(files))+' шт.\n'+link+'\n'+BRAND+'\n\nДля использования своих эмодзи может понадобиться Telegram Premium.')
recent={}
def main():
 global bot
 folder=Path(os.getenv('DATA_DIR','data'));folder.mkdir(exist_ok=True,parents=True)
 init(folder/'xtic.sqlite')
 server=http.ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8000'))),Server)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 print('XTIC · порт',server.server_port,flush=True)
 offset=0;ready=False
 while True:
  try:
   if not ready:
    bot=api('getMe')['username']
    if api('getWebhookInfo')['url']:api('deleteWebhook',drop_pending_updates=False)
    print('XTIC онлайн @'+bot,flush=True);ready=True
   for update in api('getUpdates',offset=offset,timeout=25,allowed_updates=['message','callback_query']):
    offset=update['update_id']+1
    try:
     if 'message' in update:handle(update['message'])
     if 'callback_query' in update:cb(update['callback_query'])
    except Exception as e:
     db.rollback();print('Обработка:',str(e)[:180] if isinstance(e,APIError) else type(e).__name__,flush=True)
  except APIError as e:
   print('Telegram:',e,flush=True);time.sleep(10)
  except Exception as e:
   print('Повтор подключения:',type(e).__name__,flush=True);time.sleep(5)
if __name__=='__main__':main()
