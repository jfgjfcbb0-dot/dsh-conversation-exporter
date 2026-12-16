#!/usr/bin/env python3
import io,re,zipfile,json
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
PORT=8082
MAX=20*1024*1024
LOCK='application/json; charset=utf-8'

def docx_text(b):
    z=zipfile.ZipFile(io.BytesIO(b))
    names=z.namelist()
    if 'word/document.xml' not in names:
        raise ValueError('这不是 .docx（老式 .doc 请另存为 docx 或 pdf）')
    root=ET.fromstring(z.read('word/document.xml'))
    lines=[]
    for p in root.iter(W+'p'):
        s=''.join(t.text or '' for t in p.iter(W+'t')).strip()
        lines.append(s)
    txt='\n'.join(lines)
    return re.sub(r'\n{3,}','\n\n',txt).strip()

PAGE="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>文档转文字</title><style>
*{box-sizing:border-box}
body{margin:0;padding:16px 14px 24px;font:15px/1.5 system-ui,-apple-system,"PingFang SC",sans-serif;background:#0f1115;color:#e6e6e6}
h1{font-size:17px;margin:0 0 10px;font-weight:600}
.tip{font-size:12px;color:#8a93a3;margin-bottom:14px}
.pick{display:block;background:#181c22;border:1.5px dashed #2f3846;border-radius:14px;padding:22px 14px;text-align:center;font-size:14px;color:#9ad0a9}
input[type=file]{display:none}
textarea{width:100%;height:44vh;margin-top:12px;background:#12161c;color:#dfe4ea;border:1px solid #262c36;border-radius:12px;padding:10px;font:13px/1.45 ui-monospace,monospace;resize:vertical}
button{width:100%;padding:13px;border-radius:12px;border:1px solid #2b3240;background:#222836;color:#e6e6e6;font-size:15px;margin-top:10px;font-family:inherit}
button:active{transform:scale(.985)}
#info{font-size:12px;color:#8a93a3;margin-top:8px;min-height:18px}
</style></head><body>
<h1>文档转文字</h1>
<div class="tip">选一个 .docx，提取出纯文本，复制后粘到聊天框。<br>聊天框不认 docx（只认 txt / pdf / 图片等）。</div>
<label class="pick" for="f">点击选择 .docx 文件</label>
<input type="file" id="f" accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document">
<textarea id="out" readonly placeholder="提取的文字会出现在这里…"></textarea>
<button onclick="cp()">复制全文</button>
<div id="info"></div>
<script>
const $=i=>document.getElementById(i);
$('f').onchange=async e=>{
 const file=e.target.files[0]; if(!file) return;
 $('info').textContent='正在解析 '+file.name+' …'; $('out').value='';
 try{
  const r=await fetch('/api/docx',{method:'POST',body:file});
  const d=await r.json();
  if(d.ok){
   $('out').value=d.text;
   $('info').textContent='✔ '+file.name+'：'+d.chars+' 字'+(d.chars>6000?'（超过 6000 字，模型上下文装不下，建议分段）':'');
  }else{ $('info').textContent='✘ '+d.err; }
 }catch(err){ $('info').textContent='✘ 请求失败：'+err; }
};
async function cp(){
 const t=$('out'); if(!t.value) return;
 try{ await navigator.clipboard.writeText(t.value); $('info').textContent='✔ 已复制，去聊天框粘贴'; }
 catch(e){ t.removeAttribute('readonly'); t.select(); document.execCommand('copy'); t.setAttribute('readonly',''); $('info').textContent='✔ 已复制'; }
}
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self,*a):
        pass
    def _send(self,code,body,ctype=LOCK):
        b=body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.path.split("?")[0]=="/":
            return self._send(200,PAGE,"text/html; charset=utf-8")
        return self._send(404,'{"ok":false,"err":"not found"}')
    def do_POST(self):
        if self.path.split("?")[0]!="/api/docx":
            return self._send(404,'{"ok":false,"err":"not found"}')
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<=0 or n>MAX:
                return self._send(400,json.dumps({"ok":False,"err":"文件为空或过大"},ensure_ascii=False))
            raw=self.rfile.read(n)
            txt=docx_text(raw)
            if not txt:
                return self._send(200,json.dumps({"ok":False,"err":"文档里没读到文字"},ensure_ascii=False))
            return self._send(200,json.dumps({"ok":True,"chars":len(txt),"text":txt},ensure_ascii=False))
        except Exception as e:
            return self._send(200,json.dumps({"ok":False,"err":"解析失败: %s"%e},ensure_ascii=False))

if __name__=="__main__":
    ThreadingHTTPServer(("127.0.0.1",PORT),H).serve_forever()
