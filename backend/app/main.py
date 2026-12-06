import io,os,zipfile
from fastapi import FastAPI,File,Form,HTTPException,UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pypdf import PdfReader,PdfWriter
import fitz
from PIL import Image
app=FastAPI(title="Paperflow PDF Toolkit API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],allow_methods=["*"],allow_headers=["*"])
LIMIT=int(os.getenv("MAX_UPLOAD_MB","100"))*1024*1024
async def getdata(f):
 b=await f.read()
 if not b: raise HTTPException(400,"Empty file")
 if len(b)>LIMIT: raise HTTPException(413,"File too large")
 return b
def read(b):
 try:
  r=PdfReader(io.BytesIO(b),strict=False)
  if r.is_encrypted: raise HTTPException(400,"Encrypted PDFs are unsupported")
  if not r.pages: raise HTTPException(400,"PDF has no pages")
  return r
 except HTTPException: raise
 except Exception as e: raise HTTPException(400,"Invalid PDF") from e
def ids(s,n):
 try:
  out=[]
  for x in s.split(","):
   x=x.strip()
   if "-" in x:
    a,b=map(int,x.split("-",1))
    if a>b: raise ValueError()
    out.extend(range(a-1,b))
   elif x: out.append(int(x)-1)
  if not out or any(i<0 or i>=n for i in out) or len(set(out))!=len(out): raise ValueError()
  return out
 except ValueError as e: raise HTTPException(400,f"Use valid page numbers/ranges from 1 to {n}") from e
def make(r,ix):
 w=PdfWriter()
 for i in ix:w.add_page(r.pages[i])
 b=io.BytesIO();w.write(b);return b.getvalue()
def pdf(b,name="processed.pdf"):return StreamingResponse(io.BytesIO(b),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="{name}"'})
def zipout(b,name):b.seek(0);return StreamingResponse(b,media_type="application/zip",headers={"Content-Disposition":f'attachment; filename="{name}"'})
@app.get("/api/health")
def health():return {"status":"ok"}
@app.post("/api/merge")
async def merge(files:list[UploadFile]=File(...)):
 if len(files)<2:raise HTTPException(400,"Upload at least two PDFs")
 w=PdfWriter()
 for f in files:
  for p in read(await getdata(f)).pages:w.add_page(p)
 b=io.BytesIO();w.write(b);return pdf(b.getvalue(),"merged.pdf")
@app.post("/api/extract")
async def extract(file:UploadFile=File(...),pages:str=Form(...)):
 r=read(await getdata(file));return pdf(make(r,ids(pages,len(r.pages))),"extracted.pdf")
@app.post("/api/delete")
async def delete(file:UploadFile=File(...),pages:str=Form(...)):
 r=read(await getdata(file));rm=set(ids(pages,len(r.pages)));keep=[i for i in range(len(r.pages)) if i not in rm]
 if not keep:raise HTTPException(400,"Cannot delete all pages")
 return pdf(make(r,keep),"deleted-pages.pdf")
@app.post("/api/reorder")
async def reorder(file:UploadFile=File(...),order:str=Form(...)):
 r=read(await getdata(file));ix=ids(order,len(r.pages))
 if len(ix)!=len(r.pages) or set(ix)!=set(range(len(r.pages))):raise HTTPException(400,"Specify each page exactly once")
 return pdf(make(r,ix),"reordered.pdf")
@app.post("/api/rotate")
async def rotate(file:UploadFile=File(...),angle:int=Form(90),pages:str=Form("all")):
 if angle not in (90,180,270):raise HTTPException(400,"Angle must be 90, 180 or 270")
 r=read(await getdata(file));sel=set(range(len(r.pages))) if pages=="all" else set(ids(pages,len(r.pages)));w=PdfWriter()
 for i,p in enumerate(r.pages):
  if i in sel:p.rotate(angle)
  w.add_page(p)
 b=io.BytesIO();w.write(b);return pdf(b.getvalue(),"rotated.pdf")
@app.post("/api/split")
async def split(file:UploadFile=File(...),ranges:str=Form(...)):
 r=read(await getdata(file));groups=[x.strip() for x in ranges.split(";") if x.strip()]
 if not groups:raise HTTPException(400,"Separate groups with semicolons")
 b=io.BytesIO()
 with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
  for i,g in enumerate(groups,1):z.writestr(f"part-{i}.pdf",make(r,ids(g,len(r.pages))))
 return zipout(b,"split-pdfs.zip")
@app.post("/api/resize")
async def resize(file:UploadFile=File(...),size:str=Form("A4"),width_mm:float=Form(210),height_mm:float=Form(297)):
 r=read(await getdata(file));known={"A4":(595.28,841.89),"A3":(841.89,1190.55),"Letter":(612,792)}
 if size=="Custom":
  if not(50<=width_mm<=1000 and 50<=height_mm<=1000):raise HTTPException(400,"Dimensions must be 50–1000 mm")
  wh=(width_mm*72/25.4,height_mm*72/25.4)
 elif size in known:wh=known[size]
 else:raise HTTPException(400,"Choose A4, A3, Letter or Custom")
 w=PdfWriter()
 for p in r.pages:p.scale_to(*wh);w.add_page(p)
 b=io.BytesIO();w.write(b);return pdf(b.getvalue(),"resized.pdf")
@app.post("/api/compress")
async def compress(file:UploadFile=File(...),dpi:int=Form(120),quality:int=Form(65)):
 if not(50<=dpi<=300 and 20<=quality<=95):raise HTTPException(400,"DPI 50–300 and quality 20–95")
 b=await getdata(file);read(b);src=fitz.open(stream=b,filetype="pdf");dst=fitz.open()
 try:
  for p in src:
   pix=p.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False);im=Image.frombytes("RGB",(pix.width,pix.height),pix.samples);buf=io.BytesIO();im.save(buf,"JPEG",quality=quality,optimize=True);im.close();q=dst.new_page(width=p.rect.width,height=p.rect.height);q.insert_image(q.rect,stream=buf.getvalue())
  result=dst.tobytes(deflate=True,garbage=4)
 finally:src.close();dst.close()
 return pdf(result,"compressed.pdf")
@app.post("/api/pdf-to-images")
async def pdf_to_images(file:UploadFile=File(...),format:str=Form("png"),dpi:int=Form(150)):
 fmt=format.lower()
 if fmt not in("png","jpeg","jpg") or not 72<=dpi<=300:raise HTTPException(400,"Choose PNG/JPEG and DPI 72–300")
 b=await getdata(file);read(b);doc=fitz.open(stream=b,filetype="pdf");out=io.BytesIO();ext="jpg" if fmt in("jpeg","jpg") else "png"
 try:
  with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
   for i,p in enumerate(doc,1):z.writestr(f"page-{i}.{ext}",p.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False).tobytes(ext))
 finally:doc.close()
 return zipout(out,"pdf-images.zip")
@app.post("/api/images-to-pdf")
async def images_to_pdf(files:list[UploadFile]=File(...)):
 imgs=[]
 try:
  for f in files:imgs.append(Image.open(io.BytesIO(await getdata(f))).convert("RGB"))
  if not imgs:raise HTTPException(400,"Upload images")
  out=io.BytesIO();imgs[0].save(out,format="PDF",save_all=True,append_images=imgs[1:]);return pdf(out.getvalue(),"images-to-pdf.pdf")
 finally:
  for im in imgs:im.close()
