//+------------------------------------------------------------------+
//|                                           MACD_ZigZag_Signal.mq5 |
//|                                  Copyright 2026, Antigravity     |
//|                                             https://www.mql5.com |
//+------------------------------------------------------------------+
#property copyright "Copyright 2026, Antigravity"
#property link      "https://www.mql5.com"
#property version   "1.00"
#property indicator_chart_window
#property indicator_buffers 2
#property indicator_plots   2

//--- plot BuySignal
#property indicator_label1  "BuySignal"
#property indicator_type1   DRAW_ARROW
#property indicator_color1  clrLime
#property indicator_style1  STYLE_SOLID
#property indicator_width1  2

//--- plot SellSignal
#property indicator_label2  "SellSignal"
#property indicator_type2   DRAW_ARROW
#property indicator_color2  clrRed
#property indicator_style2  STYLE_SOLID
#property indicator_width2  2

//--- Inputs
input group "--- Moving Averages ---"
input int InpMAFastPeriod = 50;      // Fast MA Period
input int InpMASlowPeriod = 200;     // Slow MA Period
input ENUM_MA_METHOD InpMAMethod = MODE_EMA; // MA Method

input group "--- MACD ---"
input int InpMACDFast = 12;          // MACD Fast Period
input int InpMACDSlow = 26;          // MACD Slow Period
input int InpMACDSignal = 9;         // MACD Signal Period

input group "--- ZigZag ---"
input int InpZigZagDepth = 3;        // ZigZag Depth
input int InpZigZagDeviation = 2;    // ZigZag Deviation
input int InpZigZagBackstep = 1;     // ZigZag Backstep

input group "--- Telegram Settings ---"
input bool InpEnableTelegram = true; // Enable Telegram Alerts
input string InpTelegramBotToken = ""; // Telegram Bot Token
input string InpTelegramChatID = "";   // Telegram Chat ID

//--- Indicator Buffers
double BuySignalBuffer[];
double SellSignalBuffer[];

//--- Handles
int maFastHandle;
int maSlowHandle;
int macdHandle;
int zigZagHandle;

//--- Global Variables
datetime lastBarTime = 0;

//+------------------------------------------------------------------+
//| Custom indicator initialization function                         |
//+------------------------------------------------------------------+
int OnInit()
  {
//--- indicator buffers mapping
   SetIndexBuffer(0, BuySignalBuffer, INDICATOR_DATA);
   SetIndexBuffer(1, SellSignalBuffer, INDICATOR_DATA);
   
   PlotIndexSetInteger(0, PLOT_ARROW, 233); // Arrow Up
   PlotIndexSetInteger(1, PLOT_ARROW, 234); // Arrow Down
   
   ArraySetAsSeries(BuySignalBuffer, true);
   ArraySetAsSeries(SellSignalBuffer, true);

//--- Get handles
   maFastHandle = iMA(_Symbol, _Period, InpMAFastPeriod, 0, InpMAMethod, PRICE_CLOSE);
   maSlowHandle = iMA(_Symbol, _Period, InpMASlowPeriod, 0, InpMAMethod, PRICE_CLOSE);
   macdHandle = iMACD(_Symbol, _Period, InpMACDFast, InpMACDSlow, InpMACDSignal, PRICE_CLOSE);
   zigZagHandle = iCustom(_Symbol, _Period, "Examples\\ZigZag", InpZigZagDepth, InpZigZagDeviation, InpZigZagBackstep);

//--- Check if handles are valid
   if(maFastHandle == INVALID_HANDLE || maSlowHandle == INVALID_HANDLE || macdHandle == INVALID_HANDLE || zigZagHandle == INVALID_HANDLE)
     {
      Print("Failed to create indicator handles. Make sure Examples\\ZigZag exists.");
      return(INIT_FAILED);
     }

   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
//| Custom indicator iteration function                              |
//+------------------------------------------------------------------+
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
   // Set arrays as series
   ArraySetAsSeries(time, true);
   ArraySetAsSeries(open, true);
   ArraySetAsSeries(high, true);
   ArraySetAsSeries(low, true);
   ArraySetAsSeries(close, true);

   int limit = rates_total - prev_calculated;
   if(limit <= 0) limit = 1; // update only last bar if already calculated
   if(prev_calculated == 0)
     {
      limit = rates_total - 1; // calculate all history
      ArrayInitialize(BuySignalBuffer, EMPTY_VALUE);
      ArrayInitialize(SellSignalBuffer, EMPTY_VALUE);
     }

   for(int i = limit; i >= 1; i--) // Iterate history, skipping the current unclosed bar (i=0)
     {
      BuySignalBuffer[i] = EMPTY_VALUE;
      SellSignalBuffer[i] = EMPTY_VALUE;
      
      // Calculate only once per completed bar
      if(i == 1 && time[1] == lastBarTime) continue; 
      
      // Get MA values
      double maFast[], maSlow[];
      if(CopyBuffer(maFastHandle, 0, i, 1, maFast) <= 0 || CopyBuffer(maSlowHandle, 0, i, 1, maSlow) <= 0) continue;
      
      // Get MACD values (Buffer 0 is MACD main line)
      double macdMain[];
      if(CopyBuffer(macdHandle, 0, i, 3, macdMain) < 3) continue; // get current and previous for momentum
      ArraySetAsSeries(macdMain, true);
      
      // Determine Trend
      bool isBullishTrend = maFast[0] > maSlow[0];
      bool isBearishTrend = maFast[0] < maSlow[0];
      
      // Determine ZigZag Structure (Find last 4 swing points)
      double swingPoints[4];
      int swingTypes[4]; // 1 for High, -1 for Low
      int pointsFound = 0;
      
      for(int j = i + 1; j < rates_total && pointsFound < 4; j++)
        {
         double zzVal[];
         if(CopyBuffer(zigZagHandle, 0, j, 1, zzVal) > 0)
           {
            if(zzVal[0] > 0 && zzVal[0] != EMPTY_VALUE && zzVal[0] != 0.0) // Valid ZigZag point
              {
               swingPoints[pointsFound] = zzVal[0];
               // Determine if it's a high or low by comparing with nearby prices
               if(zzVal[0] >= high[j]) swingTypes[pointsFound] = 1;
               else swingTypes[pointsFound] = -1;
               pointsFound++;
              }
           }
        }
        
      if(pointsFound < 4) continue; // Not enough structure data
      
      // Check for Engulfing (Bullish or Bearish) at bar i
      bool isBullishEngulfing = (close[i] > open[i]) && (open[i] <= close[i+1]) && (close[i] > open[i+1]) && (close[i+1] < open[i+1]);
      bool isBearishEngulfing = (close[i] < open[i]) && (open[i] >= close[i+1]) && (close[i] < open[i+1]) && (close[i+1] > open[i+1]);
      
      // --- BUY CONDITION ---
      if(isBullishTrend && isBullishEngulfing)
        {
         // Market Structure: Current is Low, prev is High, prev-prev is Low
         if(swingTypes[0] == -1 && swingTypes[1] == 1 && swingTypes[2] == -1) 
           {
            if(swingPoints[0] > swingPoints[2]) // Higher Low
              {
               // MACD Momentum: > 0 and Increasing (Current > Prev)
               if(macdMain[0] > 0 && macdMain[0] > macdMain[1])
                 {
                  BuySignalBuffer[i] = low[i] - 10 * _Point;
                  if(i == 1) // Only alert on the latest closed bar
                    {
                     SendAlert("BUY", time[i], close[i]);
                     lastBarTime = time[1];
                    }
                 }
              }
           }
        }
        
      // --- SELL CONDITION ---
      if(isBearishTrend && isBearishEngulfing)
        {
         // Market Structure: Current is High, prev is Low, prev-prev is High
         if(swingTypes[0] == 1 && swingTypes[1] == -1 && swingTypes[2] == 1) 
           {
            if(swingPoints[0] < swingPoints[2]) // Lower High
              {
               // MACD Momentum: < 0 and Decreasing (Current < Prev -> more negative)
               if(macdMain[0] < 0 && macdMain[0] < macdMain[1])
                 {
                  SellSignalBuffer[i] = high[i] + 10 * _Point;
                  if(i == 1) // Only alert on the latest closed bar
                    {
                     SendAlert("SELL", time[i], close[i]);
                     lastBarTime = time[1];
                    }
                 }
              }
           }
        }
     }
     
   return(rates_total);
  }

//+------------------------------------------------------------------+
//| Send Alerts (Terminal and Telegram)                              |
//+------------------------------------------------------------------+
void SendAlert(string type, datetime time, double entryPrice)
  {
   string message = StringFormat("🚨 %s SIGNAL on %s (%s) 🚨\nPrice: %.5f\nTime: %s\nStrategy: MACD + ZigZag + MA", 
                                  type, _Symbol, EnumToString(_Period), entryPrice, TimeToString(time));
                                  
   Print(message);
   
   if(InpEnableTelegram && InpTelegramBotToken != "" && InpTelegramChatID != "")
     {
      string url = "https://api.telegram.org/bot" + InpTelegramBotToken + "/sendMessage";
      string headers = "Content-Type: application/x-www-form-urlencoded\r\n";
      string payload = "chat_id=" + InpTelegramChatID + "&text=" + message;
      
      char postData[];
      StringToCharArray(payload, postData, 0, StringLen(payload));
      
      char result[];
      string resultHeaders;
      int res = WebRequest("POST", url, headers, 10000, postData, result, resultHeaders);
      
      if(res != 200)
        {
         Print("Failed to send Telegram message. Error code: ", GetLastError());
         Print("Ensure https://api.telegram.org is added to allowed WebRequest URLs in Tools -> Options -> Expert Advisors");
        }
      else 
        {
         Print("Telegram message sent successfully!");
        }
     }
  }
//+------------------------------------------------------------------+
