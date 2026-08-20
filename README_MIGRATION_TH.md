# 🚀 คู่มือย้ายเครื่อง & รันหลาย User / หลาย Port (NEXORA AI 16 BRAINS)

---

## 1. 📦 วิธีย้ายเครื่องแบบ 1-Click (Portable ย้ายไปที่ไหนก็รันได้ทันที)

โปรเจกต์นี้ได้รับการปรับแต่งให้เป็น **Fully Portable** แล้ว ไม่ยึดติดกับพาธเครื่องเก่า (ไม่ว่าจะเป็น Drive C:, D:, หรือ VPS)

### 📌 ขั้นตอนการย้ายเครื่อง:
1. **ก๊อปปี้โฟลเดอร์โปรเจกต์ทั้งหมด** (`NEXORA_AI_16_BRAINS`) ไปวางที่เครื่องใหม่หรือ VPS ไดรฟ์ไหนก็ได้
2. บนเครื่องใหม่ แค่มี **Python 3.11** ติดตั้งไว้
3. **ดับเบิลคลิก `RUN.bat`** เพียงคลิกเดียว!
   - ระบบจะตรวจหา Python อัตโนมัติ
   - สร้าง Virtual Environment (`.venv`) และลงไลบรารีให้อัตโนมัติ
   - เปิดหน้าเว็บการใช้งานให้อัตโนมัติทันที!

---

## 2. 👥 การเปลี่ยน Port & รันแยก 5 Users (5 Instances)

ระบบถูกอัปเดตให้รองรับการเปลี่ยน Port และแยกการตั้งค่าของแต่ละ User ออกจากกันอย่างเด็ดขาด (`Multi-Tenancy Isolation`)

### 📌 ตัวเลือกในการรัน:

#### **วิธีที่ 1: เปิดทั้ง 5 Users พร้อมกันด้วยคลิกเดียว (แนะนำ)**
- ดับเบิลคลิกไฟล์ **`START_5_USERS.bat`**
- ระบบจะเปิดหน้าต่างทำงานแยก 5 หน้าต่างบน Port ต่างกันทันที:
  - **User 1:** `http://127.0.0.1:8761` (ไฟล์ตั้งค่า: `data/settings_user1.json`)
  - **User 2:** `http://127.0.0.1:8762` (ไฟล์ตั้งค่า: `data/settings_user2.json`)
  - **User 3:** `http://127.0.0.1:8763` (ไฟล์ตั้งค่า: `data/settings_user3.json`)
  - **User 4:** `http://127.0.0.1:8764` (ไฟล์ตั้งค่า: `data/settings_user4.json`)
  - **User 5:** `http://127.0.0.1:8765` (ไฟล์ตั้งค่า: `data/settings_user5.json`)

#### **วิธีที่ 2: กำหนดชื่อ User และ Port เอง**
- ดับเบิลคลิกไฟล์ **`START_CUSTOM_PORT.bat`**
- กรอกชื่อ User (เช่น `user1` หรือ `client_a`) และ Port ที่ต้องการ (เช่น `8001`)

#### **วิธีที่ 3: รันผ่าน Command Line (สำหรับ Advanced Users / Scripting)**
```bash
# รัน User 1 บน Port 8761
python app.py --user user1 --port 8761

# รัน User 2 ในโหมด Live บน Port 8762
python app.py --user user2 --port 8762 --mode live
```

---

## 🔒 ข้อดีของระบบตั้งค่าแยก User (`--user`)
- แต่ละ User มีไฟล์ `settings_userX.json` ของตัวเอง การปรับเปลี่ยน TP Target, Risk %, Asset List หรือ Trading Hours ของ User หนึ่ง **จะไม่ส่งผลกระทบต่อ User อื่น**
- สามารถระบุไฟล์ `.env.userX` แยกบัญชี MT5 (Login, Password, Server) สำหรับแต่ละ User ในโหมด Live ได้ด้วย
