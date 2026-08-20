# NEXORA AI 16 BRAINS Lnw — Forex Signal Center

WebApp แม่แบบระดับ Enterprise ตามภาพ Mockup สำหรับ Forex / Gold / Crypto / Oil พร้อม Dashboard แบบ Responsive สำหรับ PC, Tablet และ Mobile

## สิ่งที่ทำงานแล้วในชุดนี้

- Dashboard โทนและโครงสร้างตาม Mockup: Sidebar, Header, การ์ด Balance/Equity/Profit, จอกราฟกลาง, Open Positions, Session Planner และ Preview Tablet/Mobile
- กราฟ Candlestick แบบ Canvas พร้อม EMA 20/50/200, Volume, RSI, MACD, Buy/Sell markers และเส้น ATR/ART SL/TP
- สินทรัพย์ 16 ตัว: Forex 10, Gold 2, Crypto 2, Oil 2 พร้อมสวิตช์เปิด–ปิด
- Signal Strength แบบ Gauge เรียงคะแนนสูงไปต่ำ
- PRIORITY_1 / PRIORITY_2 / PRIORITY_3 พร้อม Confidence Slider แยกแต่ละกลุ่มและบันทึกค่า
- AI Engine 16 Brains พร้อมสถานะและคะแนนแต่ละโมดูล
- ปุ่ม Buy, Sell, Close, Close All, Pending Order และ AutoTrade
- Open Positions / Pending Orders พร้อมปิดออเดอร์รายตัว
- TP Target 0–100 USD, Risk %, Lot และ Max Positions
- Telegram Bot Token / Chat ID, Save และ Send Test
- ทุกเมนูด้านซ้ายเปิดหน้าใช้งานของตนเอง
- Demo Engine อัปเดตราคา, กำไร, Signal, กราฟและออเดอร์อัตโนมัติ
- MT5 Python Bridge สำหรับเชื่อม Terminal ในเครื่อง Windows

## เริ่มทดลองใช้งานแบบ Demo

1. แตกไฟล์ ZIP ลงเครื่อง Windows
2. ดับเบิลคลิก `INSTALL.bat`
3. เมื่อติดตั้งเสร็จ ดับเบิลคลิก `START_DEMO.bat`
4. เว็บเปิดที่ `http://127.0.0.1:8765`

Demo Mode ไม่ส่งคำสั่งไปโบรกเกอร์ สามารถทดลองทุกปุ่มและการตั้งค่าได้อย่างปลอดภัยกว่า

## เชื่อม MT5 / Exness ในเครื่อง

1. ติดตั้ง MetaTrader 5 และ Login บัญชีใน Terminal ให้เรียบร้อย
2. ดับเบิลคลิก `INSTALL_LIVE_MT5.bat`
3. คัดลอก `.env.example` เป็น `.env` แล้วกรอก:

```env
NEXORA_MODE=live
MT5_TERMINAL_PATH=C:\Program Files\MetaTrader 5\terminal64.exe
MT5_LOGIN=เลขบัญชี
MT5_PASSWORD=รหัสผ่าน
MT5_SERVER=ชื่อ Server ตามใน MT5
ENABLE_LIVE_TRADING=false
```

4. ดับเบิลคลิก `START_LIVE_MT5.bat`
5. ตรวจ Connection Status ในหน้า Settings

> `ENABLE_LIVE_TRADING=false` จะอนุญาตให้ดูข้อมูล แต่ล็อกคำสั่งเทรดจริงไว้ ควรทดสอบกับบัญชี Demo และตรวจชื่อ Symbol ของ Exness ให้ถูกต้องก่อนเปลี่ยนเป็น `true`

## Symbol Mapping

หากชื่อ Symbol ในบัญชีมี suffix เช่น `XAUUSDm` ให้ตั้งค่าใน `.env`:

```env
SYMBOL_MAP_JSON={"XAUUSD":"XAUUSDm","BTCUSD":"BTCUSDm","USOIL":"USOILm"}
```

ชื่อจริงต้องดูจาก Market Watch ของ MT5 ในบัญชีนั้น

## Telegram

เปิดเมนู **Telegram Alerts** แล้วกรอก Bot Token และ Chat ID จากนั้นกด **Save Settings** และ **Send Test** ค่าเก็บใน `data/settings.json` บนเครื่องที่รันระบบ

## โครงสร้างสำคัญ

```text
app.py                    Python HTTP API + Web server
core/simulator.py         Demo market / signals / orders
core/mt5_bridge.py        MT5 terminal connector
core/telegram_service.py  Telegram Bot API
static/index.html         UI ทุกหน้า
static/styles.css         Responsive enterprise styling
static/app.js             Chart, API, interactions
static/assets/            Logo, developer portrait, mockup reference
data/settings.json        ค่าที่บันทึกจากหน้าเว็บ
```

## หมายเหตุการใช้งานจริง

หน้าเว็บและฟังก์ชันควบคุมพร้อมเป็นแม่แบบใช้งาน แต่ “AI 16 BRAINS” ใน Demo เป็น Signal Engine จำลองสำหรับทดสอบ UI/Workflow ไม่ใช่โมเดลรับประกันผลกำไร ก่อนใช้เงินจริงควรเพิ่มการตรวจสอบข้อมูลย้อนหลัง, forward test, spread/slippage limits, news filter, daily loss stop, audit log, authentication และสิทธิ์ผู้ใช้งาน

ผู้พัฒนา: **ณรงค์ ปรีดารัตน์**  
แบรนด์: **NEXORA AI TECHNOLOGY**
