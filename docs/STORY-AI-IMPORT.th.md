# นำเข้า Story จาก ChatGPT และ Claude

## วางข้อความหรือไฟล์ JSON

1. เปิด H3 Studio หน้า Story แล้วกด **นำเข้าจาก ChatGPT / Claude**
2. กด **คัดลอกแม่แบบให้ AI** แล้ววางใน ChatGPT หรือ Claude พร้อมโจทย์เรื่องของคุณ
3. คัดลอก JSON ที่ AI ตอบกลับมาวางในช่องนำเข้า หรือเลือกไฟล์ `.json` ขนาดไม่เกิน 2 MB
4. เลือกโปรเจกต์ถ้าต้องการใช้ตัวละครที่มีอยู่ แล้วกด **ตรวจและดูตัวอย่าง**
5. กด **บันทึกเป็นร่างใหม่** จากนั้นตรวจช็อตใน Story ก่อนสั่งผลิต

ข้อความธรรมดาจะถูกเก็บเป็นโจทย์เรื่อง ยังไม่แยกฉากอัตโนมัติ ส่วน JSON ใช้โครงสร้าง `chapters > scenes > shots` ตามแม่แบบ ระบบสร้างรหัสตอน/ฉาก/ช็อตใหม่ ล้างสถานะอนุมัติและงานผลิตเก่า ไม่เขียนทับเรื่องเดิม การเปลี่ยนข้อมูลหลังดูตัวอย่างต้องตรวจใหม่ก่อนบันทึก

ไม่ต้องมี OpenAI API key หรือ Anthropic API key สำหรับการคัดลอก/นำเข้า

### รูปแบบตัวละคร เวลา และบทพูด

- `characters` คือการเลือกตัวละครที่มีอยู่จริงใน H3 ใช้รายการ `{ "id": "รหัสจริงของตัวละคร", "outfit": "ชื่อชุด" }` รองรับรหัสแบบ string และ alias `character_id`/`outfit_name` ด้วย หากยังไม่มีตัวละครใน H3 ใช้ `characters: []` แล้วเก็บรายละเอียดรูปลักษณ์ใน `bible` ไม่ใช้ชื่อหรือคำบรรยายแทนรหัส
- `target_minutes` รองรับทศนิยมมากกว่า 0 ถึง 720 เช่น `0.5` = 30 วินาที ระบบวางแผนด้วยเวลาที่ปัดเป็นจำนวนวินาทีเต็ม
- อัตราส่วน `9:16 (Vertical)`, `9:16` และ `9:16 (Portrait Widescreen)` แปลงเป็นค่าแนวตั้งที่ Story ใช้ให้อัตโนมัติ
- บทพูดอยู่ใน `dialogue` ของช็อตเท่านั้น ระบบส่งข้อมูลนี้แยกจาก prompt ภาพและ negative prompt แล้วประกอบข้อกำหนดเสียงท้ายสุดก่อนส่ง H3 หาก `dialogue: []` จะสั่งไม่มีเสียงพูด ทั้งคำอธิบายภาพ ตัวละคร และ negative prompt ถูกจัดเป็นบันทึกการผลิตที่ห้ามอ่านออกเสียง
- การกด **Load Prompt to Generator** ส่งบทพูดแยกเช่นเดียวกัน ให้ส่งจาก Story ใหม่หลังอัปเดตโค้ด ระบบไม่รับ handoff แบบเก่าที่ฝังบทพูดรวมใน prompt

การแยกข้อมูลและกำชับพรอมป์ต์ไม่ใช่การรับประกันผลเสียงจากโมเดล 100% ควรฟังคลิปที่เรนเดอร์แล้ว หากต้องการเสียงตรงบทแบบควบคุมแน่นอน ต้องใช้การสร้างเสียงจากข้อความแยกจากเสียงที่โมเดลวิดีโอสร้าง

## ส่งตรงด้วย MCP

มีเซิร์ฟเวอร์เฉพาะ `mcp_server/story_import_server.py` สำหรับทั้ง ChatGPT และ Claude เครื่องมือนี้อ่านเรื่อง/โปรเจกต์/ตัวละคร และนำเข้าเป็นร่างใหม่ได้ แต่ไม่มีเครื่องมืออนุมัติช็อตหรือผลิตวิดีโอ

เริ่ม H3 frontend ที่พอร์ต 3000 และ backend ที่พอร์ต 8000 ตามปกติ หากเพิ่งอัปเดตโค้ด ให้เริ่ม backend ใหม่เพื่อโหลด endpoint นำเข้า ตรวจได้จาก `http://127.0.0.1:8000/api/story/import/template` ซึ่งต้องตอบ JSON

ติดตั้งหรืออัปเดต MCP dependencies ใน PowerShell ที่โฟลเดอร์โปรเจกต์:

```powershell
py -3 -m venv mcp_server/.venv
& ./mcp_server/.venv/Scripts/python.exe -m pip install -r mcp_server/requirements.txt
```

### Remote MCP สำหรับแชตของ ChatGPT และ Claude

ใช้ HTTPS tunnel/reverse proxy ที่ส่งต่อไปยัง `http://127.0.0.1:8766` และคง Host/Origin ของ HTTPS URL ไว้ ต้องส่งต่อทั้ง `/mcp`, `/consent`, `/authorize`, `/token`, `/register`, `/revoke` และ `/.well-known/*` ให้ bridge นี้ ไม่ส่ง tunnel ไปยัง backend พอร์ต 8000 โดยตรง

ติดตั้ง `cloudflared` บนเครื่องที่จะเปิด H3 ก่อน และตรวจด้วย `cloudflared --version` ว่าเรียกคำสั่งได้ จากนั้นเปิด PowerShell หน้าต่างหนึ่งเพื่อสร้าง HTTPS URL ชั่วคราว:

```powershell
cloudflared tunnel --url http://127.0.0.1:8766
```

นำ HTTPS origin ที่ได้ เช่น `https://your-h3.trycloudflare.com` มาใส่ในอีกหน้าต่างหนึ่ง จากโฟลเดอร์โปรเจกต์ (หากใช้ ngrok อยู่แล้ว ใช้ `ngrok http 8766` และ HTTPS URL ของ ngrok แทนได้):

```powershell
$env:H3_MCP_PUBLIC_URL = 'https://your-h3.trycloudflare.com'
$secretBytes = New-Object byte[] 48
$secretGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$secretGenerator.GetBytes($secretBytes)
$secretGenerator.Dispose()
$env:H3_MCP_OWNER_SECRET = [Convert]::ToBase64String($secretBytes)
& ./mcp_server/.venv/Scripts/python.exe mcp_server/story_import_server.py --http
```

ค่า `H3_MCP_OWNER_SECRET` เป็นรหัสตั้งค่าของเจ้าของเครื่อง ความยาว 32–256 ตัวอักษร ใช้กรอกในหน้า **Connect H3 Story** เท่านั้น หากต้องการดูค่าเพื่อคัดลอก ให้พิมพ์ `$env:H3_MCP_OWNER_SECRET` ในเครื่องของคุณเอง ไม่วางรหัสนี้ในแชตหรือ URL

เชื่อมด้วย URL `https://your-h3.trycloudflare.com/mcp`:

- **ChatGPT:** ใน Settings ส่วน Apps/Connectors เปิด Developer mode หากบัญชี/ผู้ดูแลอนุญาต แล้วสร้าง custom app/connector ด้วย MCP URL นี้ เลือก OAuth เมื่อมีตัวเลือก
- **Claude:** ใน Settings > Connectors เพิ่ม custom connector ด้วย MCP URL เดียวกัน รองรับการเชื่อมจากแชตเว็บและแอปผ่าน remote connector
- เมื่อเปิดหน้า **Connect H3 Story** ตรวจชื่อ client และ callback แล้วกรอกรหัสเจ้าของเครื่องเพื่ออนุญาต

Remote Claude ต้องเข้าถึงเซิร์ฟเวอร์ทางอินเทอร์เน็ตผ่าน HTTPS พอร์ต 443 ดังนั้น `localhost` และ URL ที่ใส่พอร์ต 8766 ไม่ใช่ URL สำหรับนำไปเพิ่มใน Claude ส่วน bridge เองยังฟังเฉพาะ loopback พอร์ต 8766

OAuth ใช้ authorization code + PKCE, access token 1 ชั่วโมง, refresh token 7 วัน และเก็บสถานะไว้ในหน่วยความจำ รีสตาร์ต bridge จะเพิกถอน token ทั้งหมด ต้องเชื่อมบัญชีใหม่ URL tunnel ที่เปลี่ยนต้องแก้ `H3_MCP_PUBLIC_URL` และเพิ่ม connector ใหม่ด้วย จึงเหมาะกับ H3 ส่วนตัวที่เปิดบนเครื่องนี้ ไม่ใช่เซิร์ฟเวอร์หลายผู้ใช้

### ตัวอย่างคำสั่งในแชต

> ใช้ H3 Story อ่านรูปแบบนำเข้าก่อน แล้วเขียนเรื่องสั้น 1 นาที แยกฉากและพรอมป์ต์รายช็อต ตรวจตัวอย่างด้วย h3_story_import ก่อนบันทึก

หลังตรวจตัวอย่างแล้ว:

> บันทึกเรื่องนี้เป็นร่างใหม่ใน H3

AI เรียก `h3_story_import(content=..., confirm=false)` เพื่อดูตัวอย่าง และ `confirm=true` เพื่อบันทึก เรื่องที่ส่งเข้ามาจะแสดงในรายการร่างของหน้า Story ภายในประมาณ 5 วินาที เปิดร่างนั้นเพื่อแก้ไขต่อ โดยร่างที่กำลังแก้ยังไม่ถูกเปลี่ยนอัตโนมัติ

### Local stdio สำหรับ client ที่รองรับ

เซิร์ฟเวอร์เดียวกันรันแบบ stdio ได้โดยไม่ใส่ `--http` และไม่ต้องใช้ tunnel สำหรับ Claude Code หรือ MCP client ที่รองรับการเรียก Python ในเครื่อง ตัวอย่าง config (เปลี่ยน `C:/path/to/project` เป็นพาธจริง):

```json
{
  "mcpServers": {
    "h3-story-import": {
      "command": "C:/path/to/project/mcp_server/.venv/Scripts/python.exe",
      "args": ["C:/path/to/project/mcp_server/story_import_server.py"]
    }
  }
}
```

การติดตั้ง local MCP ใน Claude Desktop ให้ใช้ช่องทาง desktop extension/config ที่เวอร์ชันนั้นรองรับ หากต้องการใช้ในแชตให้เลือก remote connector ด้านบน

## ทดสอบและแก้ปัญหา

```powershell
Push-Location backend
& ./venv/Scripts/python.exe -m unittest discover -s tests -p 'test_story*.py'
Pop-Location
Push-Location mcp_server
& ./.venv/Scripts/python.exe -m unittest test_story_import_server test_story_import_auth
Pop-Location
```

- `404` ที่ `/api/story/import/template`: เริ่ม backend ใหม่จากโค้ดล่าสุด
- JSON ไม่ผ่าน: ใช้แม่แบบและคัดลอก object ให้ครบ ห้ามใส่คำอธิบายนอก JSON; รับ code block `json` ได้
- ตัวละครไม่พบ: เลือกโปรเจกต์ให้ตรง ใช้รหัสจาก H3 จริง หรือใช้ `characters: []` แล้วเลือกตัวละครภายหลัง
- `401` ที่ `/mcp` เมื่อเปิด URL ตรง ๆ เป็นพฤติกรรมปกติ ต้องทำ OAuth ผ่าน connector ก่อน
- `421` / Host หรือ Origin ไม่ถูกต้อง: ตรวจว่า tunnel ส่งต่อ Host/Origin เดียวกับ `H3_MCP_PUBLIC_URL`
- เชื่อมไม่ได้หลังรีสตาร์ต: เชื่อม connector ใหม่ เพราะ token เก่าถูกล้างแล้ว

คู่มือผู้ให้บริการ (ตรวจเมื่อ 30 พฤศจิกายน 2026):

- [เชื่อม MCP ใน ChatGPT](https://developers.openai.com/plugins/deploy/connect-chatgpt)
- [Claude custom connectors และข้อกำหนดเครือข่าย](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
- [Claude Desktop local MCP](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)

ชุดทดสอบในเครื่องยืนยัน parser, preview/save และ OAuth/MCP transport ได้ การเชื่อมบัญชี ChatGPT/Claude จริงต้องทำหลังตั้งค่า HTTPS URL และอนุญาตผ่านบัญชีของคุณ
