//+------------------------------------------------------------------+
//|                                              NEXORA_SignalPro.mq5 |
//|                       NEXORA AI Signal Pro - Enterprise Edition   |
//|                  Multi-Timeframe Confluence Signal Generator      |
//|                    (c) 2026 NEXORA AI Trading Systems             |
//|                                                                    |
//|  FEATURES:                                                         |
//|   - 7-Layer Confluence Filter (Institutional Grade)               |
//|   - Multi-Timeframe Analysis (D1/H4/H1/M15)                      |
//|   - Market Structure Engine (ZigZag HH/HL/LH/LL)                 |
//|   - Price Action Engine (Engulfing, Pin Bar, Inside Bar)          |
//|   - ATR-based Dynamic TP1/TP2/SL Lines on Chart                  |
//|   - Real-time Dashboard Panel                                      |
//|   - Telegram Alert with Full Signal Detail                        |
//|   - CSV Signal Logger for Performance Tracking                    |
//|                                                                    |
//|  TIMEFRAME: M15 / H1 (Recommended)                               |
//|  STYLE:     Swing Trading / Intraday                               |
//+------------------------------------------------------------------+
#property copyright   "NEXORA AI Trading Systems © 2026"
#property link        "https://t.me/NexoraAI"
#property version     "2.00"
#property description "Enterprise-Grade Multi-Confluence Signal Generator"
#property indicator_chart_window
#property indicator_buffers 2
#property indicator_plots   2

//--- Arrow Plots
#property indicator_label1  "NEXORA BUY"
#property indicator_type1   DRAW_ARROW
#property indicator_color1  clrSpringGreen
#property indicator_style1  STYLE_SOLID
#property indicator_width1  3

#property indicator_label2  "NEXORA SELL"
#property indicator_type2   DRAW_ARROW
#property indicator_color2  clrOrangeRed
#property indicator_style2  STYLE_SOLID
#property indicator_width2  3

//==========================================================================
//  INPUT PARAMETERS — ENTERPRISE CONFIGURABLE
//==========================================================================

input group "════ 📊 MULTI-TIMEFRAME TREND FILTER ════"
input ENUM_TIMEFRAMES InpMacroTF    = PERIOD_H4;   // Macro Trend Timeframe (Big Picture)
input ENUM_TIMEFRAMES InpSessionTF  = PERIOD_H1;   // Session Trend Timeframe
input int   InpEMAFast              = 21;           // Fast EMA Period
input int   InpEMAMid               = 50;           // Mid EMA Period
input int   InpEMASlow              = 200;          // Slow EMA Period (Institutional Bias)

input group "════ 📈 MACD MOMENTUM ENGINE ════"
input int   InpMACDFast             = 12;           // MACD Fast Period
input int   InpMACDSlow             = 26;           // MACD Slow Period
input int   InpMACDSignal           = 9;            // MACD Signal Period

input group "════ 🔬 MARKET STRUCTURE ENGINE ════"
input int   InpZZDepth              = 5;            // ZigZag Depth
input int   InpZZDeviation          = 3;            // ZigZag Deviation
input int   InpZZBackstep           = 2;            // ZigZag Backstep
input int   InpSwingLookback        = 200;          // Bars to look back for swings

input group "════ 🎯 ATR RISK ENGINE ════"
input int   InpATRPeriod            = 14;           // ATR Period
input double InpATRMultSL           = 1.5;          // SL = ATR × this value
input double InpATRMultTP1          = 2.0;          // TP1 = ATR × this value
input double InpATRMultTP2          = 3.5;          // TP2 = ATR × this value
input double InpMinATR              = 0.0;          // Min ATR to trade (0=disabled, filter sideway)

input group "════ 🕯️ PRICE ACTION ENGINE ════"
input bool  InpUseEngulfing         = true;         // Detect Bullish/Bearish Engulfing
input bool  InpUsePinBar            = true;         // Detect Pin Bar / Hammer / Shooting Star
input bool  InpUseInsideBar         = false;        // Detect Inside Bar Breakout
input double InpPinBarRatio         = 0.65;         // Pin Bar: Wick ratio threshold (0.0-1.0)

input group "════ 📊 VOLUME FILTER ════"
input bool  InpUseVolumeFilter      = true;         // Enable Volume Surge Filter
input int   InpVolumeMA             = 20;           // Volume SMA Period
input double InpVolumeMultiplier    = 1.3;          // Volume must be > SMA × this

input group "════ ⏰ SESSION TIME FILTER ════"
input bool  InpUseSessionFilter     = false;        // Enable Trading Session Filter
input int   InpBrokerTZOffset       = -4;           // Broker Server Offset from GMT+7 (e.g. -4 for GMT+3 Broker)
input int   InpLondonOpen           = 15;           // London Open Hour (GMT+7)
input int   InpNYOpen               = 20;           // New York Open Hour (GMT+7)
input int   InpAsiaOpen             = 7;            // Asia Open Hour (GMT+7)

input group "════ 🔴 CONFLUENCE THRESHOLD ════"
input int   InpMinConfluence        = 5;            // Minimum confluence score to signal (max 7)

input group "════ 📱 TELEGRAM ALERTS ════"
input bool  InpEnableTelegram       = true;         // Enable Telegram Alerts
input string InpBotToken            = "";           // Telegram Bot Token
input string InpChatID              = "";           // Telegram Chat ID / Group ID

input group "════ 🖥️ DISPLAY SETTINGS ════"
input bool  InpShowDashboard        = true;         // Show Real-time Dashboard Panel
input bool  InpShowTPSLLines        = true;         // Show TP1/TP2/SL Lines on Chart
input bool  InpShowConfluenceLabel  = true;         // Show Confluence Score on Arrow
input bool  InpEnableCSVLog         = true;         // Log signals to CSV file
input color InpBuyColor             = clrSpringGreen;  // Buy Signal Color
input color InpSellColor            = clrOrangeRed;    // Sell Signal Color
input int   InpArrowSize            = 3;            // Arrow Size (1-5)

//==========================================================================
//  INDICATOR BUFFERS
//==========================================================================
double BuyBuffer[];
double SellBuffer[];

//==========================================================================
//  HANDLES
//==========================================================================
// Current TF
int h_EMAFast_Cur, h_EMAMid_Cur, h_EMASlow_Cur;
int h_MACD_Cur;
int h_ZigZag_Cur;
int h_ATR_Cur;
int h_VolMA_Cur;

// Session TF (H1)
int h_EMAFast_H1, h_EMAMid_H1;

// Macro TF (H4)
int h_EMAFast_H4, h_EMASlow_H4;

//==========================================================================
//  STATE VARIABLES
//==========================================================================
datetime g_LastBarTime  = 0;
int      g_SignalCount  = 0;
int      g_BuyCount     = 0;
int      g_SellCount    = 0;
int      g_ObjID        = 0;  // Unique object counter
string   g_CSVFileName  = "";
string   g_IndicatorName = "NEXORA_SignalPro";

//==========================================================================
//  STRUCTURE: Signal Data
//==========================================================================
struct SignalData
  {
   string   type;           // "BUY" or "SELL"
   int      confluence;     // Score out of 7
   double   entry;
   double   sl;
   double   tp1;
   double   tp2;
   double   atr;
   double   rr1;
   double   rr2;
   datetime time;
   bool     hasEngulfing;
   bool     hasPinBar;
   bool     hasVolume;
  };

//==========================================================================
//  ON INIT
//==========================================================================
int OnInit()
  {
   // Setup buffers
   SetIndexBuffer(0, BuyBuffer,  INDICATOR_DATA);
   SetIndexBuffer(1, SellBuffer, INDICATOR_DATA);
   ArraySetAsSeries(BuyBuffer,  true);
   ArraySetAsSeries(SellBuffer, true);
   ArrayInitialize(BuyBuffer,  EMPTY_VALUE);
   ArrayInitialize(SellBuffer, EMPTY_VALUE);

   // Arrow codes
   PlotIndexSetInteger(0, PLOT_ARROW, 241); // Arrow Up (Filled)
   PlotIndexSetInteger(1, PLOT_ARROW, 242); // Arrow Down (Filled)
   PlotIndexSetInteger(0, PLOT_ARROW_SHIFT, -15);
   PlotIndexSetInteger(1, PLOT_ARROW_SHIFT,  15);

   // Short name
   IndicatorSetString(INDICATOR_SHORTNAME, "NEXORA SignalPro v2.0");

   // ── Current TF Handles ──────────────────────────────
   h_EMAFast_Cur = iMA(_Symbol, _Period, InpEMAFast, 0, MODE_EMA, PRICE_CLOSE);
   h_EMAMid_Cur  = iMA(_Symbol, _Period, InpEMAMid,  0, MODE_EMA, PRICE_CLOSE);
   h_EMASlow_Cur = iMA(_Symbol, _Period, InpEMASlow, 0, MODE_EMA, PRICE_CLOSE);
   h_MACD_Cur    = iMACD(_Symbol, _Period, InpMACDFast, InpMACDSlow, InpMACDSignal, PRICE_CLOSE);
   h_ZigZag_Cur  = iCustom(_Symbol, _Period, "Examples\\ZigZag", InpZZDepth, InpZZDeviation, InpZZBackstep);
   h_ATR_Cur     = iATR(_Symbol, _Period, InpATRPeriod);
   h_VolMA_Cur   = iMA(_Symbol, _Period, InpVolumeMA, 0, MODE_SMA, PRICE_CLOSE); // placeholder, use tick vol

   // ── Session TF (H1) Handles ─────────────────────────
   h_EMAFast_H1  = iMA(_Symbol, InpSessionTF, InpEMAFast, 0, MODE_EMA, PRICE_CLOSE);
   h_EMAMid_H1   = iMA(_Symbol, InpSessionTF, InpEMAMid,  0, MODE_EMA, PRICE_CLOSE);

   // ── Macro TF (H4) Handles ───────────────────────────
   h_EMAFast_H4  = iMA(_Symbol, InpMacroTF, InpEMAFast, 0, MODE_EMA, PRICE_CLOSE);
   h_EMASlow_H4  = iMA(_Symbol, InpMacroTF, InpEMASlow, 0, MODE_EMA, PRICE_CLOSE);

   // Validate handles
   if(h_EMAFast_Cur==INVALID_HANDLE || h_EMAMid_Cur==INVALID_HANDLE || h_EMASlow_Cur==INVALID_HANDLE ||
      h_MACD_Cur==INVALID_HANDLE    || h_ZigZag_Cur==INVALID_HANDLE  || h_ATR_Cur==INVALID_HANDLE    ||
      h_EMAFast_H1==INVALID_HANDLE  || h_EMAMid_H1==INVALID_HANDLE   ||
      h_EMAFast_H4==INVALID_HANDLE  || h_EMASlow_H4==INVALID_HANDLE)
     {
      Alert("NEXORA SignalPro: Failed to create indicator handles! Check that Examples\\ZigZag exists.");
      return INIT_FAILED;
     }

   // CSV Log Setup
   if(InpEnableCSVLog)
     {
      g_CSVFileName = g_IndicatorName + "_" + _Symbol + "_" + EnumToString(_Period) + ".csv";
      int fh = FileOpen(g_CSVFileName, FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
      if(fh != INVALID_HANDLE)
        {
         FileWrite(fh, "DateTime","Symbol","TF","Signal","Entry","SL","TP1","TP2","ATR","RR1","RR2","Confluence","Engulfing","PinBar","VolumeSurge");
         FileClose(fh);
        }
     }

   Print("✅ NEXORA SignalPro v2.0 Initialized on ", _Symbol, " ", EnumToString(_Period));
   return INIT_SUCCEEDED;
  }

//==========================================================================
//  ON DEINIT
//==========================================================================
void OnDeinit(const int reason)
  {
   // Remove all chart objects created by this indicator
   ObjectsDeleteAll(0, g_IndicatorName);
   Comment("");
   Print("NEXORA SignalPro: Deinitialized.");
  }

//==========================================================================
//  MAIN CALCULATION LOOP
//==========================================================================
int OnCalculate(const int rates_total,
                const int prev_calculated,
                const datetime &time[],
                const double &open[],
                const double &high[],
                const double &low[],
                const double &close[],
                const long &tick_volume[],
                const long &volume[],
                const int &spread[])
  {
   if(rates_total < InpEMASlow + 50) return 0; // Need enough history

   ArraySetAsSeries(time,   true);
   ArraySetAsSeries(open,   true);
   ArraySetAsSeries(high,   true);
   ArraySetAsSeries(low,    true);
   ArraySetAsSeries(close,  true);
   ArraySetAsSeries(tick_volume, true);

   // Only process when a new bar forms
   if(time[0] == g_LastBarTime)
     {
      // Always update dashboard on every tick
      if(InpShowDashboard) DrawDashboard(open, high, low, close, tick_volume);
      return rates_total;
     }

   // ── New bar confirmed ──────────────────────────────
   int bar = 1; // Always check the last CLOSED bar (index 1)

   // ── Gather all indicator values ────────────────────
   double emaFast[], emaMid[], emaSlow[];
   double macdMain[], macdSignal[];
   double atrVal[];
   double emaFastH1[], emaMidH1[];
   double emaFastH4[], emaSlowH4[];

   if(CopyBuffer(h_EMAFast_Cur, 0, bar, 3, emaFast)   < 3) return rates_total;
   if(CopyBuffer(h_EMAMid_Cur,  0, bar, 1, emaMid)    < 1) return rates_total;
   if(CopyBuffer(h_EMASlow_Cur, 0, bar, 1, emaSlow)   < 1) return rates_total;
   if(CopyBuffer(h_MACD_Cur,    0, bar, 3, macdMain)  < 3) return rates_total;
   if(CopyBuffer(h_MACD_Cur,    1, bar, 1, macdSignal)< 1) return rates_total;
   if(CopyBuffer(h_ATR_Cur,     0, bar, 1, atrVal)    < 1) return rates_total;
   if(CopyBuffer(h_EMAFast_H1,  0, 0,   1, emaFastH1) < 1) return rates_total;
   if(CopyBuffer(h_EMAMid_H1,   0, 0,   1, emaMidH1)  < 1) return rates_total;
   if(CopyBuffer(h_EMAFast_H4,  0, 0,   1, emaFastH4) < 1) return rates_total;
   if(CopyBuffer(h_EMASlow_H4,  0, 0,   1, emaSlowH4) < 1) return rates_total;

   ArraySetAsSeries(emaFast,  true);
   ArraySetAsSeries(macdMain, true);

   double atr = atrVal[0];

   // ═══════════════════════════════════════════════════
   //  LAYER 1: MACRO TREND (H4) — EMA Institutional Bias
   // ═══════════════════════════════════════════════════
   bool macroLong  = emaFastH4[0] > emaSlowH4[0]; // EMA21 > EMA200 on H4
   bool macroShort = emaFastH4[0] < emaSlowH4[0];

   // ═══════════════════════════════════════════════════
   //  LAYER 2: SESSION TREND (H1) — Momentum Bias
   // ═══════════════════════════════════════════════════
   bool sessionLong  = emaFastH1[0] > emaMidH1[0]; // EMA21 > EMA50 on H1
   bool sessionShort = emaFastH1[0] < emaMidH1[0];

   // ═══════════════════════════════════════════════════
   //  LAYER 3: CURRENT TF TREND (EMA Stack)
   // ═══════════════════════════════════════════════════
   bool curLong  = emaFast[0] > emaMid[0] && emaMid[0] > emaSlow[0];
   bool curShort = emaFast[0] < emaMid[0] && emaMid[0] < emaSlow[0];

   // ═══════════════════════════════════════════════════
   //  LAYER 4: MARKET STRUCTURE (ZigZag HH/HL or LH/LL)
   // ═══════════════════════════════════════════════════
   bool structureLong  = false;
   bool structureShort = false;
   GetMarketStructure(bar, rates_total, high, low, structureLong, structureShort);

   // ═══════════════════════════════════════════════════
   //  LAYER 5: PRICE ACTION (Engulfing / Pin Bar / Inside Bar)
   // ═══════════════════════════════════════════════════
   bool engulfingBull = false, engulfingBear = false;
   bool pinBarBull    = false, pinBarBear    = false;
   bool insideBarBreakBull = false, insideBarBreakBear = false;

   if(InpUseEngulfing)   GetEngulfing(bar, open, high, low, close, engulfingBull, engulfingBear);
   if(InpUsePinBar)      GetPinBar(bar, open, high, low, close, pinBarBull, pinBarBear);
   if(InpUseInsideBar)   GetInsideBarBreak(bar, open, high, low, close, insideBarBreakBull, insideBarBreakBear);

   bool priceActionBull = engulfingBull || pinBarBull || insideBarBreakBull;
   bool priceActionBear = engulfingBear || pinBarBear || insideBarBreakBear;

   // ═══════════════════════════════════════════════════
   //  LAYER 6: MACD MOMENTUM
   // ═══════════════════════════════════════════════════
   bool macdBull = macdMain[0] > 0 && macdMain[0] > macdMain[1]; // Above zero & rising
   bool macdBear = macdMain[0] < 0 && macdMain[0] < macdMain[1]; // Below zero & falling

   // ═══════════════════════════════════════════════════
   //  LAYER 7: ATR FILTER (No Sideway Markets)
   // ═══════════════════════════════════════════════════
   bool atrOK = (InpMinATR <= 0) || (atr >= InpMinATR * _Point);

   // ═══════════════════════════════════════════════════
   //  BONUS: VOLUME SURGE
   // ═══════════════════════════════════════════════════
   bool volumeSurge = false;
   if(InpUseVolumeFilter)
     {
      double avgVol = 0;
      for(int k=1; k<=InpVolumeMA; k++) avgVol += (double)tick_volume[k];
      avgVol /= InpVolumeMA;
      if(avgVol > 0) volumeSurge = ((double)tick_volume[bar] >= avgVol * InpVolumeMultiplier);
     }
   else volumeSurge = true; // Pass if filter disabled

   // ═══════════════════════════════════════════════════
   //  SESSION TIME FILTER
   // ═══════════════════════════════════════════════════
   bool sessionOK = true;
   if(InpUseSessionFilter)
     {
      MqlDateTime dt; TimeToStruct(time[bar], dt);
      int hr = (dt.hour - InpBrokerTZOffset + 24) % 24; // Convert broker bar hour to GMT+7 hour
      bool isLondon = (hr >= InpLondonOpen && hr < 24);
      bool isNY     = (hr >= InpNYOpen     || hr < 5);
      bool isAsia   = (hr >= InpAsiaOpen   && hr < 12);
      sessionOK = isLondon || isNY || isAsia;
     }

   // ═══════════════════════════════════════════════════
   //  CONFLUENCE SCORING
   // ═══════════════════════════════════════════════════
   // Calculate TP/SL levels
   double sl_dist  = atr * InpATRMultSL;
   double tp1_dist = atr * InpATRMultTP1;
   double tp2_dist = atr * InpATRMultTP2;

   // ── BUY SIGNAL ──────────────────────────────────
   if(macroLong && sessionLong && structureLong && priceActionBull && macdBull && atrOK && sessionOK)
     {
      int score = 0;
      if(macroLong)        score++;  // L1
      if(sessionLong)      score++;  // L2
      if(curLong)          score++;  // L3
      if(structureLong)    score++;  // L4
      if(priceActionBull)  score++;  // L5
      if(macdBull)         score++;  // L6
      if(volumeSurge)      score++;  // L7 (Bonus)

      if(score >= InpMinConfluence)
        {
         double entry = close[bar];
         double sl    = entry - sl_dist;
         double tp1   = entry + tp1_dist;
         double tp2   = entry + tp2_dist;

         BuyBuffer[bar] = low[bar] - atr * 0.3;

         SignalData sig;
         sig.type         = "BUY";
         sig.confluence   = score;
         sig.entry        = entry;
         sig.sl           = sl;
         sig.tp1          = tp1;
         sig.tp2          = tp2;
         sig.atr          = atr;
         sig.rr1          = (tp1 - entry) / (entry - sl);
         sig.rr2          = (tp2 - entry) / (entry - sl);
         sig.time         = time[bar];
         sig.hasEngulfing = engulfingBull;
         sig.hasPinBar    = pinBarBull;
         sig.hasVolume    = volumeSurge;

         OnSignal(sig, bar, high, low, time);
         g_BuyCount++;
         g_SignalCount++;
        }
     }

   // ── SELL SIGNAL ─────────────────────────────────
   if(macroShort && sessionShort && structureShort && priceActionBear && macdBear && atrOK && sessionOK)
     {
      int score = 0;
      if(macroShort)       score++;  // L1
      if(sessionShort)     score++;  // L2
      if(curShort)         score++;  // L3
      if(structureShort)   score++;  // L4
      if(priceActionBear)  score++;  // L5
      if(macdBear)         score++;  // L6
      if(volumeSurge)      score++;  // L7 (Bonus)

      if(score >= InpMinConfluence)
        {
         double entry = close[bar];
         double sl    = entry + sl_dist;
         double tp1   = entry - tp1_dist;
         double tp2   = entry - tp2_dist;

         SellBuffer[bar] = high[bar] + atr * 0.3;

         SignalData sig;
         sig.type         = "SELL";
         sig.confluence   = score;
         sig.entry        = entry;
         sig.sl           = sl;
         sig.tp1          = tp1;
         sig.tp2          = tp2;
         sig.atr          = atr;
         sig.rr1          = (entry - tp1) / (sl - entry);
         sig.rr2          = (entry - tp2) / (sl - entry);
         sig.time         = time[bar];
         sig.hasEngulfing = engulfingBear;
         sig.hasPinBar    = pinBarBear;
         sig.hasVolume    = volumeSurge;

         OnSignal(sig, bar, high, low, time);
         g_SellCount++;
         g_SignalCount++;
        }
     }

   g_LastBarTime = time[0];
   if(InpShowDashboard) DrawDashboard(open, high, low, close, tick_volume);
   return rates_total;
  }

//==========================================================================
//  MODULE 1: MARKET STRUCTURE ENGINE (ZigZag Based)
//==========================================================================
void GetMarketStructure(int bar, int rates_total,
                        const double &high[], const double &low[],
                        bool &isLong, bool &isShort)
  {
   isLong  = false;
   isShort = false;

   // Collect last 4 significant swing points
   double swings[4];
   int    swingDir[4]; // 1=High, -1=Low
   int    found = 0;

   int lookback = MathMin(InpSwingLookback, rates_total - bar - 1);

   for(int j = bar + 1; j < bar + lookback && found < 4; j++)
     {
      double zzBuf[];
      if(CopyBuffer(h_ZigZag_Cur, 0, j, 1, zzBuf) < 1) continue;
      double val = zzBuf[0];
      if(val == 0 || val == EMPTY_VALUE) continue;

      swings[found]   = val;
      swingDir[found] = (val >= high[j]) ? 1 : -1;
      found++;
     }

   if(found < 4) return;

   // Structure:  s[0]=most recent, s[1], s[2], s[3]=oldest
   // Bullish Structure: HL pattern — most recent LOW > previous LOW
   if(swingDir[0] == -1 && swingDir[2] == -1)
     {
      if(swings[0] > swings[2]) // Higher Low
         isLong = true;
     }

   // Bearish Structure: LH pattern — most recent HIGH < previous HIGH
   if(swingDir[0] == 1 && swingDir[2] == 1)
     {
      if(swings[0] < swings[2]) // Lower High
         isShort = true;
     }
  }

//==========================================================================
//  MODULE 2: PRICE ACTION ENGINE
//==========================================================================
void GetEngulfing(int bar, const double &open[], const double &high[],
                  const double &low[], const double &close[],
                  bool &bull, bool &bear)
  {
   bull = false; bear = false;
   if(bar + 1 >= ArraySize(close)) return;
   double prevBody = MathAbs(close[bar+1] - open[bar+1]);
   double curBody  = MathAbs(close[bar]   - open[bar]);
   if(prevBody < _Point || curBody < _Point) return;

   bool prevBear = close[bar+1] < open[bar+1];
   bool prevBull = close[bar+1] > open[bar+1];
   bool curBull  = close[bar]   > open[bar];
   bool curBear  = close[bar]   < open[bar];

   // Bullish Engulfing: Previous is bearish, current is bullish and fully engulfs
   if(prevBear && curBull && open[bar] <= close[bar+1] && close[bar] >= open[bar+1])
      bull = true;

   // Bearish Engulfing: Previous is bullish, current is bearish and fully engulfs
   if(prevBull && curBear && open[bar] >= close[bar+1] && close[bar] <= open[bar+1])
      bear = true;
  }

void GetPinBar(int bar, const double &open[], const double &high[],
               const double &low[], const double &close[],
               bool &bull, bool &bear)
  {
   bull = false; bear = false;
   if(bar >= ArraySize(close)) return;

   double totalRange = high[bar] - low[bar];
   if(totalRange < _Point * 5) return;

   double body      = MathAbs(close[bar] - open[bar]);
   double upperWick = high[bar]  - MathMax(open[bar], close[bar]);
   double lowerWick = MathMin(open[bar], close[bar]) - low[bar];

   // Bullish Pin Bar (Hammer): Long lower wick, small body near the top
   if(lowerWick >= totalRange * InpPinBarRatio && body <= totalRange * 0.3)
      bull = true;

   // Bearish Pin Bar (Shooting Star): Long upper wick, small body near the bottom
   if(upperWick >= totalRange * InpPinBarRatio && body <= totalRange * 0.3)
      bear = true;
  }

void GetInsideBarBreak(int bar, const double &open[], const double &high[],
                       const double &low[], const double &close[],
                       bool &bull, bool &bear)
  {
   bull = false; bear = false;
   if(bar + 2 >= ArraySize(close)) return;

   // Inside bar: bar+1 is inside bar+2 (mother bar)
   bool isInsideBar = (high[bar+1] <= high[bar+2] && low[bar+1] >= low[bar+2]);
   if(!isInsideBar) return;

   // Current bar (bar) breaks out of the inside bar's range
   if(close[bar] > high[bar+1]) bull = true; // Bullish breakout
   if(close[bar] < low[bar+1])  bear = true; // Bearish breakout
  }

//==========================================================================
//  MODULE 3: SIGNAL ACTIONS (Arrow + TP/SL Lines + Telegram + CSV)
//==========================================================================
void OnSignal(SignalData &sig, int bar,
              const double &high[], const double &low[],
              const datetime &time[])
  {
   string objPrefix = g_IndicatorName + "_" + IntegerToString(g_ObjID++);
   color  sigColor  = (sig.type == "BUY") ? InpBuyColor : InpSellColor;

   // ── Confluence Label above/below arrow ─────────────
   if(InpShowConfluenceLabel)
     {
      string lblName = objPrefix + "_LBL";
      string label   = sig.type + " [" + IntegerToString(sig.confluence) + "/7]";
      double lblY    = (sig.type == "BUY") ? low[bar]  - (sig.atr * 0.8)
                                           : high[bar] + (sig.atr * 0.8);

      ObjectCreate(0, lblName, OBJ_TEXT, 0, time[bar], lblY);
      ObjectSetString(0,  lblName, OBJPROP_TEXT,  label);
      ObjectSetInteger(0, lblName, OBJPROP_COLOR, sigColor);
      ObjectSetInteger(0, lblName, OBJPROP_FONTSIZE, 8);
      ObjectSetString(0,  lblName, OBJPROP_FONT, "Arial Bold");
      ObjectSetInteger(0, lblName, OBJPROP_ANCHOR, (sig.type=="BUY") ? ANCHOR_UPPER : ANCHOR_LOWER);
     }

   // ── TP/SL Horizontal Lines ──────────────────────────
   if(InpShowTPSLLines)
     {
      DrawHLine(objPrefix+"_SL",  sig.sl,  time[bar], clrCrimson,     STYLE_SOLID, "SL");
      DrawHLine(objPrefix+"_TP1", sig.tp1, time[bar], clrDodgerBlue,  STYLE_DASH,  "TP1 ("+DoubleToString(sig.rr1,1)+"R)");
      DrawHLine(objPrefix+"_TP2", sig.tp2, time[bar], clrDeepSkyBlue, STYLE_DOT,   "TP2 ("+DoubleToString(sig.rr2,1)+"R)");
     }

   // ── Telegram Alert ──────────────────────────────────
   if(InpEnableTelegram) SendTelegram(sig);

   // ── CSV Log ─────────────────────────────────────────
   if(InpEnableCSVLog) LogSignalCSV(sig);

   // ── Terminal Print ──────────────────────────────────
   Print("🚀 NEXORA SIGNAL | ", sig.type, " | Score: ", sig.confluence, "/7 | Entry: ", DoubleToString(sig.entry, _Digits),
         " | SL: ", DoubleToString(sig.sl, _Digits), " | TP1: ", DoubleToString(sig.tp1, _Digits),
         " | TP2: ", DoubleToString(sig.tp2, _Digits));
  }

//+------------------------------------------------------------------+
//  Draw a Ray (one-sided horizontal line) from a specific time      |
//+------------------------------------------------------------------+
void DrawHLine(string name, double price, datetime startTime,
               color clr, ENUM_LINE_STYLE style, string label)
  {
   if(ObjectFind(0, name) >= 0) ObjectDelete(0, name);
   ObjectCreate(0, name, OBJ_TREND, 0, startTime, price, startTime + PeriodSeconds(_Period)*50, price);
   ObjectSetInteger(0, name, OBJPROP_COLOR,     clr);
   ObjectSetInteger(0, name, OBJPROP_STYLE,     style);
   ObjectSetInteger(0, name, OBJPROP_WIDTH,     1);
   ObjectSetInteger(0, name, OBJPROP_RAY_RIGHT, false);
   ObjectSetString(0,  name, OBJPROP_TOOLTIP,   label + " @ " + DoubleToString(price, _Digits));
  }

//==========================================================================
//  MODULE 4: DASHBOARD PANEL
//==========================================================================
void DrawDashboard(const double &open[], const double &high[],
                   const double &low[], const double &close[],
                   const long &tick_volume[])
  {
   double emaFast[], emaMid[], emaSlow[];
   double macdMain[];
   double emaFastH1[], emaMidH1[];
   double emaFastH4[], emaSlowH4[];
   double atrVal[];

   if(CopyBuffer(h_EMAFast_Cur, 0, 0, 1, emaFast)    < 1) return;
   if(CopyBuffer(h_EMAMid_Cur,  0, 0, 1, emaMid)     < 1) return;
   if(CopyBuffer(h_EMASlow_Cur, 0, 0, 1, emaSlow)    < 1) return;
   if(CopyBuffer(h_MACD_Cur,    0, 0, 1, macdMain)   < 1) return;
   if(CopyBuffer(h_ATR_Cur,     0, 0, 1, atrVal)     < 1) return;
   if(CopyBuffer(h_EMAFast_H1,  0, 0, 1, emaFastH1)  < 1) return;
   if(CopyBuffer(h_EMAMid_H1,   0, 0, 1, emaMidH1)   < 1) return;
   if(CopyBuffer(h_EMAFast_H4,  0, 0, 1, emaFastH4)  < 1) return;
   if(CopyBuffer(h_EMASlow_H4,  0, 0, 1, emaSlowH4)  < 1) return;

   string tf   = EnumToString(_Period);
   string bull = "🟢";
   string bear = "🔴";
   string neut = "⚪";

   string d1Bias = (emaFastH4[0] > emaSlowH4[0]) ? bull + " BULL" : bear + " BEAR";
   string h1Bias = (emaFastH1[0] > emaMidH1[0])  ? bull + " BULL" : bear + " BEAR";
   string tfBias = (emaFast[0]   > emaMid[0])     ? bull + " BULL" : bear + " BEAR";
   string macdBias = (macdMain[0] > 0) ? bull + " Positive" : bear + " Negative";

   double spread_pts = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) * _Point;
   double atr = atrVal[0];

   string dash = "";
   dash += "╔══════ NEXORA Signal Pro ══════╗\n";
   dash += "║  " + _Symbol + "  │  TF: " + tf + "  │  " + TimeToString(TimeCurrent(), TIME_MINUTES) + "  ║\n";
   dash += "╠═══════════════════════════════╣\n";
   dash += "║  📊 TREND FILTER              ║\n";
   dash += "║  H4 Bias  : " + d1Bias + "         ║\n";
   dash += "║  H1 Bias  : " + h1Bias + "         ║\n";
   dash += "║  " + tf + " Bias : " + tfBias + "         ║\n";
   dash += "║  MACD     : " + macdBias + "   ║\n";
   dash += "╠═══════════════════════════════╣\n";
   dash += "║  📈 MARKET DATA               ║\n";
   dash += "║  ATR(" + IntegerToString(InpATRPeriod) + ")  : " + DoubleToString(atr/_Point,0) + " pts            ║\n";
   dash += "║  Spread   : " + DoubleToString(spread_pts/_Point,0) + " pts            ║\n";
   dash += "╠═══════════════════════════════╣\n";
   dash += "║  📊 SESSION SIGNALS           ║\n";
   dash += "║  Buy Signals  : " + IntegerToString(g_BuyCount) + "             ║\n";
   dash += "║  Sell Signals : " + IntegerToString(g_SellCount) + "             ║\n";
   dash += "║  Total        : " + IntegerToString(g_SignalCount) + "             ║\n";
   dash += "╚═══════════════════════════════╝\n";
   dash += " Min Confluence: " + IntegerToString(InpMinConfluence) + "/7\n";

   Comment(dash);
  }

//==========================================================================
//  MODULE 5: TELEGRAM ALERT
//==========================================================================
void SendTelegram(SignalData &sig)
  {
   if(InpBotToken == "" || InpChatID == "") return;

   string emoji   = (sig.type == "BUY") ? "📈" : "📉";
   string tfStr   = EnumToString(_Period);
   string paTypes = "";
   if(sig.hasEngulfing) paTypes += "Engulfing ";
   if(sig.hasPinBar)    paTypes += "PinBar ";
   if(paTypes == "")    paTypes = "Candle Pattern";

   string msg = emoji + " *NEXORA SIGNAL PRO*\n";
   msg += "══════════════════════\n";
   msg += "📍 *Symbol*  : " + _Symbol + "\n";
   msg += "⏱️ *TF*       : " + tfStr + "\n";
   msg += "📊 *Signal*  : *" + sig.type + "*\n";
   msg += "━━━━━━━━━━━━━━━━━━━━━━\n";
   msg += "💰 *Entry*   : " + DoubleToString(sig.entry, _Digits) + "\n";
   msg += "🛡️ *SL*       : " + DoubleToString(sig.sl,    _Digits) + "\n";
   msg += "🎯 *TP1*      : " + DoubleToString(sig.tp1,   _Digits) + "\n";
   msg += "🎯 *TP2*      : " + DoubleToString(sig.tp2,   _Digits) + "\n";
   msg += "━━━━━━━━━━━━━━━━━━━━━━\n";
   msg += "📐 *RR1*      : 1:" + DoubleToString(sig.rr1, 2) + "\n";
   msg += "📐 *RR2*      : 1:" + DoubleToString(sig.rr2, 2) + "\n";
   msg += "📏 *ATR*      : " + DoubleToString(sig.atr / _Point, 0) + " pts\n";
   msg += "━━━━━━━━━━━━━━━━━━━━━━\n";
   msg += "🔥 *Confluence* : " + IntegerToString(sig.confluence) + "/7\n";
   msg += "🕯️ *PA Pattern* : " + paTypes + "\n";
   msg += "📡 *Volume Surge*: " + (sig.hasVolume ? "✅ Yes" : "❌ No") + "\n";
   msg += "━━━━━━━━━━━━━━━━━━━━━━\n";
   msg += "🕒 " + TimeToString(sig.time, TIME_DATE|TIME_MINUTES) + "\n";
   msg += "_Powered by NEXORA AI_";

   string url      = "https://api.telegram.org/bot" + InpBotToken + "/sendMessage";
   string headers  = "Content-Type: application/x-www-form-urlencoded\r\n";

   // URL-encode the message for POST
   string encoded  = UrlEncode(msg);
   string payload  = "chat_id=" + InpChatID + "&text=" + encoded + "&parse_mode=Markdown";

   char   postData[];
   char   result[];
   string resultHeaders;
   StringToCharArray(payload, postData, 0, StringLen(payload));

   ResetLastError();
   int httpCode = WebRequest("POST", url, headers, 10000, postData, result, resultHeaders);

   if(httpCode == 200)
      Print("✅ Telegram alert sent for ", sig.type, " signal.");
   else
      Print("❌ Telegram WebRequest failed. HTTP: ", httpCode, " | Error: ", GetLastError(),
            " | Add https://api.telegram.org to Tools > Options > Expert Advisors");
  }

//+------------------------------------------------------------------+
//  Simple URL Encoder for Telegram text                             |
//+------------------------------------------------------------------+
string UrlEncode(string text)
  {
   string result = "";
   int len = StringLen(text);
   for(int i = 0; i < len; i++)
     {
      ushort ch = StringGetCharacter(text, i);
      if((ch>='A'&&ch<='Z')||(ch>='a'&&ch<='z')||(ch>='0'&&ch<='9')||
          ch=='_'||ch=='.'||ch=='-'||ch=='~')
         result += ShortToString(ch);
      else if(ch == ' ')
         result += "+";
      else
         result += StringFormat("%%%02X", ch);
     }
   return result;
  }

//==========================================================================
//  MODULE 6: CSV SIGNAL LOGGER
//==========================================================================
void LogSignalCSV(SignalData &sig)
  {
   if(g_CSVFileName == "") return;
   int fh = FileOpen(g_CSVFileName, FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(fh == INVALID_HANDLE) return;
   FileSeek(fh, 0, SEEK_END);
   FileWrite(fh,
             TimeToString(sig.time, TIME_DATE|TIME_MINUTES),
             _Symbol,
             EnumToString(_Period),
             sig.type,
             DoubleToString(sig.entry, _Digits),
             DoubleToString(sig.sl,    _Digits),
             DoubleToString(sig.tp1,   _Digits),
             DoubleToString(sig.tp2,   _Digits),
             DoubleToString(sig.atr,   _Digits),
             DoubleToString(sig.rr1,   2),
             DoubleToString(sig.rr2,   2),
             IntegerToString(sig.confluence),
             (sig.hasEngulfing ? "YES":"NO"),
             (sig.hasPinBar    ? "YES":"NO"),
             (sig.hasVolume    ? "YES":"NO")
            );
   FileClose(fh);
  }
//+------------------------------------------------------------------+
//  END OF NEXORA_SignalPro.mq5                                       |
//+------------------------------------------------------------------+
