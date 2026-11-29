# คู่มือติดตั้งและใช้งาน AI H3 Studio ทีละขั้นตอน

คู่มือนี้ใช้กับ Windows และโค้ดใน repository นี้ โปรแกรมมีสามส่วนที่ต้องทำงานร่วมกัน: หน้าเว็บ Next.js พอร์ต3000, Backend Python พอร์ต8000 และ ComfyUI สำหรับ AI พอร์ต8188 การนำซอร์สขึ้น GitHub ไม่ได้ทำให้บริการทั้งสามออนไลน์ และ GitHub Pages ไม่สามารถรัน Backend หรือ GPU ของโปรแกรมนี้ได้

## 1. เตรียมเครื่องและโปรแกรม

1. ติดตั้ง [Git for Windows](https://git-scm.com/downloads/win)
2. ติดตั้ง [Node.js](https://nodejs.org/en/download) รุ่น LTS ที่รองรับ dependencies ของโปรเจกต์ โค้ดใช้ Next.js16 และ React19; ไม่ใช้ Node รุ่นเก่าอย่าง18
3. ติดตั้ง [Python 3.11 แบบ64บิต](https://www.python.org/downloads/windows/) และเลือก Add Python to PATH ตัว Backend ในเครื่องพัฒนาทดสอบบน Python3.11 ให้แยก Python ของ Backend ออกจาก Python ที่ ComfyUI จัดมาให้
4. ติดตั้ง [FFmpeg และ FFprobe](https://ffmpeg.org/download.html) สำหรับอ่านข้อมูลคลิป ตัดต่อ รวมคลิป และ export เลือก Windows build จากลิงก์บนเว็บ FFmpeg แล้วเพิ่มโฟลเดอร์ `bin` เข้า PATH
5. ติดตั้ง [ComfyUI](https://github.com/Comfy-Org/ComfyUI) ตามคู่มือของผู้พัฒนา และไดรเวอร์ GPU ให้เหมาะกับชุดติดตั้งนั้น
6. เตรียมพื้นที่ SSD สำหรับโมเดลและวิดีโอ ซึ่งไม่ได้รวมใน repository ความต้องการ RAM/VRAM ขึ้นกับ workflow โมเดล ความละเอียด และจำนวนเฟรม ไม่มีตัวเลข VRAM เดียวที่รับประกันได้ทุกโหมด เริ่มทดสอบด้วย Low VRAM คลิปสั้นและความละเอียดต่ำก่อน

เปิด PowerShell ใหม่หลังติดตั้ง แล้วตรวจ:

```powershell
git --version
node --version
npm.cmd --version
python --version
ffmpeg -version
ffprobe -version
```

ถ้าคำสั่งใดไม่พบ ให้แก้ PATH และเปิด Terminal ใหม่ก่อนทำขั้นตอนถัดไป

## 2. ดาวน์โหลดโปรเจกต์

ใช้โฟลเดอร์ที่เขียนไฟล์ได้ เช่น `C:\AI` และหลีกเลี่ยงโฟลเดอร์ที่ซิงก์ไฟล์ระหว่างเครื่องขณะโปรแกรมทำงาน

```powershell
New-Item -ItemType Directory -Path C:\AI -Force
Set-Location C:\AI
git clone https://github.com/tontheonelove/Ai-H3-Studio-Generator.git
Set-Location .\Ai-H3-Studio-Generator
```

หรือกด Code → Download ZIP ใน GitHub แล้วแตกไฟล์ก่อนใช้งาน วิธี ZIP จะใช้ `git pull` อัปเดตไม่ได้

## 3. ติดตั้ง dependencies ครั้งแรก

จากโฟลเดอร์โปรเจกต์ ดับเบิลคลิก `install.bat` หรือรัน:

```powershell
.\install.bat
```

ตัวติดตั้งจะสร้างไฟล์เฉพาะเครื่องถ้ายังไม่มี ติดตั้ง Node dependencies, สร้าง Prisma client/ฐานข้อมูล, build หน้าเว็บ และสร้าง Python virtual environment พร้อม dependencies รอจนแสดงว่าติดตั้งเสร็จ หากล้มเหลวให้อ่าน error ก่อนหน้า ไม่ต้องลบฐานข้อมูลหรือใช้คำสั่ง reset

| ไฟล์/โฟลเดอร์ | หน้าที่ |
|---|---|
| `.env` | ตำแหน่ง SQLite ผ่าน DATABASE_URL |
| `backend/.env` | ตัวอย่างค่าของ Backend; การรันแบบกำหนดเองต้องโหลด env เข้าสู่ process ด้วย |
| `backend/config.json` | ค่าการเชื่อมต่อและ path ของเครื่องนี้ |
| `backend/venv/` | Python dependencies |
| `node_modules/` | Node dependencies |
| `.next/` | หน้าเว็บที่ build แล้ว |

ขั้นตอนเทียบเท่าสำหรับผู้ที่ต้องการติดตั้งเอง รันจากรากโปรเจกต์บนเครื่องใหม่ที่ยังไม่มีไฟล์ตั้งค่า:

```powershell
Copy-Item .env.example .env
Copy-Item backend/.env.example backend/.env
Copy-Item backend/config.example.json backend/config.json
npm.cmd ci
npx.cmd prisma generate
npx.cmd prisma db push
python -m venv backend/venv
& .\backend\venv\Scripts\python.exe -m pip install --upgrade pip
& .\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd run build
```

อย่าคัดลอก example ทับไฟล์ตั้งค่าของเครื่องเดิมโดยไม่สำรองก่อน การติดตั้งต้องใช้อินเทอร์เน็ต; build อาจดาวน์โหลดฟอนต์ตามหน้าเว็บที่กำหนดไว้

## 4. เตรียม ComfyUI และโมเดล

1. เปิด ComfyUI ให้เข้า `http://127.0.0.1:8188` ได้
2. โหลด workflow จาก `backend/workflows/` ลง ComfyUI และตรวจ missing nodes ก่อนสั่งงานจาก Studio ไฟล์ `.api.json` เป็น API prompt; หาก UI รุ่นที่ใช้อยู่เปิดไม่ได้ ให้ตรวจ class_type กับ `/object_info` หรือใช้ API แทน ไม่ใช่ทุกไฟล์ API JSON จะเป็น graph ที่ UI เปิดแก้ได้ทันที
3. ติดตั้ง custom nodes ที่ workflow ต้องใช้ สำหรับ Low VRAM ต้องมี loaders GGUF ที่ตรงกับ workflow ใช้ [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF) เป็นแหล่งอ้างอิง และติดตั้ง dependencies ด้วย Python ของ ComfyUI
4. ดาวน์โหลดโมเดลจากแหล่งที่ผู้พัฒนาเผยแพร่ ตรวจเงื่อนไขการใช้งานของแต่ละโมเดลแยกจาก MIT ของซอร์สโปรแกรม
5. วางโมเดลในโฟลเดอร์ให้ถูก แล้วรีสตาร์ต ComfyUI หลังงานปัจจุบันเสร็จ

รายการหลักที่ workflow ปกติใช้:

| ชื่อไฟล์ | ตำแหน่งใต้ ComfyUI |
|---|---|
| `minimax_h3_fl2va_pruned_int8_convrot.safetensors` | `models/diffusion_models/` |
| `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | `models/diffusion_models/` |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `models/text_encoders/` |
| `minimax_h3_video_vae_int8_convrot.safetensors` | `models/vae/` |
| `minimax_h3_audio_vae_fp32.safetensors` | `models/vae/` |
| `pika_h3_flex_fl2va_v1_bf16.safetensors` | `models/loras/` |
| `pika_h3_flex_ref2va_v1_bf16.safetensors` | `models/loras/` |
| `gemma4_e4b_it_fp8_scaled.safetensors` | `models/text_encoders/` สำหรับช่วยเขียน Prompt/เรื่อง |

แหล่งโมเดลอ้างอิงจาก workflow ของโปรเจกต์: [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3), [Kijai/MiniMax-H3-experimental](https://huggingface.co/Kijai/MiniMax-H3-experimental), [Comfy-Org/gemma-4](https://huggingface.co/Comfy-Org/gemma-4) และรายการลิงก์รายไฟล์ใน [README](../README.md) ชื่อไฟล์ที่มีอยู่จริงต้องตรงกับ workflow/config; ไม่เปลี่ยนชื่อไฟล์โมเดลคนละชนิดเพื่อให้ผ่านการตรวจ

Low VRAM ใช้ diffusion `.gguf` ใน `models/unet/` และ text encoder `.gguf` ใน `models/text_encoders/` ตรวจชื่อจาก `*_gguf.api.json` ส่วนการ upscale ใช้ RelayVSR เพิ่มเติม ไม่จำเป็นต้องเปิด upscale ในการทดสอบครั้งแรก

**การเขียนเรื่องใช้ Gemma ผ่าน ComfyUI** ต้องมี `TextGenerateV2`, `CLIPLoader`, `PreviewAny` และโมเดล Gemma ตามตาราง การตั้ง `llm_model_filename` เป็น GGUF ใน config อย่างเดียวไม่ได้ติดตั้งโมเดลสำหรับเส้นทางนี้

## 5. ตั้งค่า path ของเครื่อง

แก้ `backend/config.json` โดยอ้างโฟลเดอร์ ComfyUI ที่มี `main.py` ตัวอย่างส่วนที่ต้องเปลี่ยน:

```json
{
  "comfyui_root": "D:\\ComfyUI_windows_portable\\ComfyUI",
  "comfyui_api_base_url": "http://127.0.0.1:8188",
  "comfyui_input_dir": "D:\\ComfyUI_windows_portable\\ComfyUI\\input",
  "comfyui_output_dir": "D:\\ComfyUI_windows_portable\\ComfyUI\\output",
  "comfyui_models_dir": "D:\\ComfyUI_windows_portable\\ComfyUI\\models",
  "ffmpeg_path": "C:\\ffmpeg\\bin\\ffmpeg.exe"
}
```

นี่เป็นตัวอย่างเฉพาะบางค่า ให้แก้ค่าในไฟล์เต็มที่คัดลอกจาก example ไม่ต้องลบค่าที่เหลือ JSON ต้องใช้ `\\` แทน backslash และห้ามมี comma หลังรายการสุดท้าย หาก FFmpeg อยู่ใน PATH ให้ใช้ `"ffmpeg_path": ""`; FFprobe ต้องมีด้วย โดยทั่วไปอยู่โฟลเดอร์เดียวกัน

สำหรับ RunPod ให้ตั้งค่าจากหน้า **ตั้งค่า** ทดสอบการเชื่อมต่อก่อนบันทึก ใช้ URL ของ ComfyUI endpoint จริง เครื่องที่เปิดเว็บยังต้องเชื่อมถึง Backend พอร์ต8000 ไม่ใส่ token ลงใน repository

## 6. เปิดและตรวจระบบ

1. เปิด ComfyUI ก่อน
2. รัน `.\start.bat` สคริปต์จะ build หน้าเว็บใหม่และเปิด Backend/Frontend
3. เปิด `http://localhost:3000`
4. เปิด `http://localhost:8000/docs` เพื่อตรวจว่า Backend พร้อม
5. ในหน้า **ตั้งค่า** ทดสอบ ComfyUI และตรวจ path ก่อนสั่งงาน
6. ทดลองคลิปสั้นหนึ่งช็อตด้วย Low VRAM ความละเอียดต่ำก่อนทำงานยาว

`start-fast.bat` ใช้ build เดิม จึงเหมาะหลัง build สำเร็จแล้วเท่านั้น หลังแก้หรืออัปเดตโค้ดให้ใช้ `start.bat` ปิดหน้าต่าง Backend และ Frontend เพื่อหยุดโปรแกรม รอให้ export/งานเขียนบันทึกเสร็จก่อน

ถ้าต้องการรันเอง ให้เปิดสอง Terminal จากรากโปรเจกต์:

```powershell
# Terminal 1
Set-Location backend
& .\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2
npm.cmd run build
npm.cmd start -- -H 127.0.0.1 -p 3000
```

ใช้ Backend หนึ่ง process เนื่องจากคิวและ worker อยู่ใน process หากใช้มือถือใน LAN สคริปต์ start เปิด listen บนทุก interface ให้ใช้ IP เครื่องเซิร์ฟเวอร์แทน localhost และอนุญาต Firewall เฉพาะเครือข่ายที่ไว้ใจ โปรแกรมไม่มีระบบบัญชีผู้ใช้สำหรับเปิดบริการสาธารณะโดยตรง

## 7. เริ่มใช้งานทีละเมนู

### 7.1 โปรเจกต์และตัวละคร

1. สร้างโปรเจกต์ในเมนู **โปรเจค** เพื่อแยกงาน
2. เพิ่มตัวละคร รูปอ้างอิง คำบรรยาย และชุดตามที่ต้องการ
3. เลือกโปรเจกต์เดียวกันตอนผลิต เลือกตัวละครจากคลังนั้น
4. ตรวจรูปและคำบรรยายก่อนผลิต ชื่อชุดเป็นชื่อสำหรับเลือก ส่วนรายละเอียดชุดเป็นเงื่อนไขภาพ ไม่ใช่บทพูด

### 7.2 สร้างคลิปสั้น

1. เข้า **สร้างคลิปสั้น** เลือกโหมดและโปรเจกต์
2. กรอกภาพเหตุการณ์และบทพูดที่ต้องการ เลือกเวลา ความละเอียด และอัตราส่วน
3. โหมดภาพ/เฟรมต้องแนบรูปตามช่องที่กำหนด หากเลือกตัวละครใน T2V ระบบใช้ REF2VA ตามเงื่อนไขในหน้าเว็บ
4. กดสร้าง แล้วดูสถานะคิวและประวัติ รอให้สำเร็จก่อนดาวน์โหลดหรือนำไปตัดต่อ

### 7.3 วางเรื่องทั้งเรื่องและเขียน Prompt

1. เข้า **วางเรื่องทั้งเรื่อง** (`/story`)
2. ใส่ชื่อเรื่องและ **แนวคิดหรือโจทย์เรื่อง** ต้องมีโจทย์ ไม่ใช่ชื่ออย่างเดียว เช่น “หญิงสาวตามหารองเท้าที่หายไปก่อนสัมภาษณ์งาน จบแบบอบอุ่นปนตลก”
3. กำหนดความยาว1–720นาที เช่น3นาทีสำหรับทดลอง หรือ60/120นาทีสำหรับเรื่องยาว กำหนดเวลาต่อช็อตเริ่มต้น
4. เลือกโปรเจกต์ ตัวละคร รูปแบบภาพ และอัตราส่วน
5. กด **คิดโครงเรื่อง** แล้วตรวจเรื่องย่อ ความจำกลาง และแต่ละตอน
6. เลือกตอนและกด **แตกฉากของตอนนี้** จากนั้นเลือกฉากและกด **เขียน Prompt ชุดถัดไปของฉากนี้** หรือใช้ **เขียนบทและ Prompt ทั้งเรื่อง** เพื่อทำส่วนที่เหลือต่อเป็นลำดับ
7. แก้เหตุการณ์ กล้อง Prompt ภาพ บทพูดไทย เวลา และสถานะต่อเนื่องในช็อตที่เลือก
8. ติ๊ก **ตรวจช็อตนี้แล้ว พร้อมผลิต** แล้วกดผลิตช็อตนั้น การเขียนเรื่องไม่สั่งผลิตวิดีโออัตโนมัติ และการแก้เนื้อหาจะล้างการยืนยัน
9. บันทึกร่าง เปิดต่อจากรายการร่าง และกด **สำรอง JSON** เก็บสำเนา หากหยุดงานเขียน ระบบหยุดหลังชุดปัจจุบันและเก็บส่วนที่สำเร็จไว้

ความยาวที่กำหนดเป็นงบเวลา ไม่รับประกันความยาววิดีโอสำเร็จหรือเวลาในการประมวลผล เรื่องยาวต้องตรวจความต่อเนื่องและบทพูดด้วยตนเองก่อนผลิตเป็นจำนวนมาก

### 7.4 สร้างเสียงพูด (ติดตั้งเพิ่ม)

1. ฟีเจอร์เสียงต้องมี [Dots-TTS-ComfyUI](https://github.com/Saganaki22/Dots-TTS-ComfyUI) ใน ComfyUI
2. จากรากโปรเจกต์ รันตัวช่วยต่อไปนี้ใน PowerShell ปรับ path ให้ตรงเครื่อง:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-dots-tts.ps1 -ComfyUIRoot "D:\ComfyUI_windows_portable\ComfyUI" -DownloadModel
```

3. ถ้าไม่ใช่ ComfyUI portable ให้เพิ่ม `-PythonPath` ชี้ Python ของ ComfyUI การติดตั้งนี้ดาวน์โหลดโมเดลและแก้ compatibility ของ node ตามสคริปต์ ควรทำเมื่อ ComfyUI ไม่มีงานกำลังประมวลผล
4. รีสตาร์ต ComfyUI เข้า **สร้างเสียงพูด** เลือกเสียง ใส่ข้อความ และทดสอบประโยคสั้นก่อน ใช้ตัวอย่างเสียงที่ได้รับอนุญาตหากสร้างเสียงประจำตัว

### 7.5 ตัดต่อ ย้อมสี และ export

1. เข้า **Auto Video Editor** เลือกร่างหรือสร้างร่างใหม่
2. เพิ่มคลิปลง timeline จัดลำดับและเลือกคลิปเพื่อแก้ใน Inspector
3. ปรับจุดเข้า–ออก แบ่งคลิป ลบช่วง ความเร็ว เสียง fade และ crop ตามต้องการ
4. เปิดแท็บสี เลือก preset หรือปรับความสว่าง contrast saturation และอุณหภูมิสี ตรวจ preview ก่อน export การย้อมสีถูกใช้กับไฟล์ export ด้วย
5. เพิ่มเพลง ปรับระดับเสียง จุดเริ่ม/สิ้นสุดและ fade เพื่อลดเสียงทับบทพูด
6. เลือกอัตราส่วน FPS และตัวเลือก export รอจนเสร็จแล้วเปิดไฟล์ผลลัพธ์ตรวจภาพ เสียง สี และความยาว
7. บันทึกร่าง EP เพื่อนำมาตัดต่อภายหลัง ร่างที่ไม่ใช้ลบได้จากปุ่มลบร่างและหน้าต่างยืนยัน การลบร่างไม่ได้ลบไฟล์ export ที่สำเร็จแล้ว

## 8. อัปเดตโปรแกรม

สำรองข้อมูลตามขั้นตอน9 และหยุด Backend/Frontend ก่อน จากรากโปรเจกต์:

```powershell
git status
git pull --ff-only
npm.cmd ci
npx.cmd prisma generate
npx.cmd prisma db push
& .\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\start.bat
```

ถ้า `git pull` แจ้งมีไฟล์แก้ไขหรือประวัติ diverged ให้เก็บงานและแก้ conflict ก่อน ห้ามใช้ `reset --hard` เพื่อข้ามปัญหาโดยไม่สำรอง `prisma db push` ต้องตรวจคำเตือนการเปลี่ยนข้อมูลก่อนตอบยืนยัน

## 9. สำรองและย้ายเครื่อง

1. หยุดโปรแกรมและงานที่กำลังเขียนไฟล์
2. สำรองฐานข้อมูล SQLite ตาม DATABASE_URL ใน `.env` ค่าเริ่มต้นคือ `prisma/dev.db`
3. สำรอง `outputs/` ทั้งหมด โดยเฉพาะตัวละคร เสียงอ้างอิง ร่าง editor และ story รวมถึงวิดีโอ/เพลงที่เกี่ยวข้อง หากเปลี่ยน outputs_dir ให้สำรองโฟลเดอร์ที่ตั้งจริง
4. สำรอง `.env`, `backend/config.json` และการตั้งค่าเฉพาะเครื่องแยกไว้ในที่ส่วนตัว ร่างบางส่วนของหนังสั้นอยู่ใน browser storage ให้ใช้เครื่องมือสำรองในหน้าเว็บที่มีอยู่ก่อนย้าย browser
5. เครื่องใหม่ติดตั้งโปรแกรม/โมเดลก่อน แล้วคืนฐานข้อมูลและ outputs พร้อมแก้ path ของเครื่องใหม่ ไม่คัดลอก `node_modules` หรือ `venv` ข้ามเครื่อง

GitHub เก็บซอร์ส ไม่ได้สำรองโปรเจกต์ส่วนตัว วิดีโอ รูปอ้างอิง ฐานข้อมูล หรือโมเดลให้โดยอัตโนมัติ

## 10. แก้ปัญหาที่พบบ่อย

| อาการ | ตรวจตามลำดับ |
|---|---|
| ปุ่มเขียนเรื่องกดไม่ได้ | กรอกช่องแนวคิด/โจทย์เรื่อง ตรวจว่ามีงานเขียนค้างหรือไม่ |
| ไม่พบ Backend | เปิดหน้าต่าง Backend ดู error และลอง `http://localhost:8000/docs` |
| ComfyUI เชื่อมต่อไม่ได้ | ตรวจ8188, URL ใน Settings, Firewall และ process ComfyUI |
| ไม่พบ TextGenerateV2/โมเดล Gemma | อัปเดต ComfyUI ให้มี node นี้และวางโมเดลใน text_encoders ตามชื่อที่โค้ดใช้ |
| AI ส่ง JSON ไม่ครบ/ไม่ถูกต้อง | ลดขนาดงานเป็นตอนหรือชุดช็อต แล้วลองใหม่ ส่วนที่สำเร็จแล้วเก็บอยู่ ตรวจ log ComfyUI เพิ่มเติม |
| GPU out of memory | ลดความละเอียด/เวลา ใช้ Low VRAM ปิด upscale และหลีกเลี่ยงงาน GPU พร้อมกัน |
| ไม่พบ ffmpeg/ffprobe | ตรวจสองคำสั่งในขั้นตอน1 และ path ใน config แล้วเปิด Backend ใหม่ |
| Port already in use | ปิด server เก่าที่เปิดซ้ำ ตรวจเจ้าของพอร์ตก่อนหยุด process |
| Prisma client/database error | ตรวจ `.env`, รัน prisma generate/db push และอ่าน error ก่อนแก้ข้อมูล |
| หน้าเว็บยังเป็นรุ่นเก่า | ปิด Frontend เดิมแล้วใช้ start.bat แทน start-fast.bat |
| Preview กระตุก | ทดลองไฟล์ต้นฉบับ ตรวจ codec/ความละเอียด เครื่อง และ browser; ตรวจไฟล์ export แยกจาก preview |

Log หลักอยู่ในหน้าต่าง Backend, Frontend และ ComfyUI เวลาแจ้งปัญหาแนบข้อความ error กับขั้นตอนที่ทำ และลบ token หรือข้อมูลส่วนตัวออกก่อน

## 11. สำหรับนักพัฒนาและการตรวจสอบ

จากรากโปรเจกต์:

```powershell
npx.cmd tsc --noEmit
$env:PYTHONPATH = 'backend'
& .\backend\venv\Scripts\python.exe -m unittest discover -s backend/tests -q
node scripts/test-character-draft.cjs
node scripts/test-editor-color.cjs
node scripts/test-editor-draft.cjs
node scripts/test-editor-playback.cjs
node scripts/test-story.cjs
```

การทดสอบแบบจำลองไม่แทนการทดสอบ GPU จริง หลังติดตั้งเครื่องใหม่ให้ทดลองเขียนเรื่องสั้นหนึ่งเรื่อง ผลิตหนึ่งช็อต และ export หนึ่งครั้ง

## 12. อัปโหลดซอร์สขึ้น GitHub

สำหรับเจ้าของ repository จากรากโปรเจกต์:

```powershell
git remote -v
git status --short
git diff
git add .
git diff --cached --stat
git diff --cached --name-only
git commit -m "docs: update installation and usage guide"
git push origin main
```

ตรวจ staged files ก่อน commit ทุกครั้ง ห้ามมี `.env`, `backend/config.json`, ฐานข้อมูล, token, รูป/เสียงส่วนตัว, outputs หรือโมเดล `.gguf/.safetensors` ถ้าจะเปลี่ยนซอร์สด้วยให้ใช้ข้อความ commit ที่อธิบายขอบเขตจริง GitHub อาจให้ลงชื่อเข้าใช้ผ่าน Git Credential Manager; ไม่ใส่รหัสผ่านหรือ token ในคำสั่ง/remote URL

หลัง push เปิด [repository](https://github.com/tontheonelove/Ai-H3-Studio-Generator) ตรวจ commit และคู่มือ ถ้าถูกปฏิเสธเพราะมี remote changes ให้ fetch และตรวจความต่างก่อนรวมงาน ไม่ใช้ force push
