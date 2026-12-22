# -*- coding: utf-8 -*-
"""
predict_daily.py  (整合 TWSE 抓檔 + 本週缺檔自動補 + 週檔回退 + PENDING/CLOSED/ PARTIAL 修正 + 狀態摘要)
用法：
  python predict_daily.py 20250923 1101
  python predict_daily.py 1101
"""
import os, re, sys, json, glob, time
import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests

# Configure logging for CLI script
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

# ---------------- 基本路徑 ----------------
def find_project_root(start_dir=None):
    start = os.path.abspath(start_dir or os.getcwd())
    cur = start
    while True:
        need = ["BBAND", "BIAS", "KD", "MACD", "RSI", "twse_daily_cache", "AllRawData"]
        if all(os.path.isdir(os.path.join(cur, d)) for d in need):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return start
        cur = parent

PROJECT_ROOT    = find_project_root()
BASE_ALLRAWDATA = os.path.join(PROJECT_ROOT, "AllRawData")
TWSE_CACHE_DIR  = os.path.join(PROJECT_ROOT, "twse_daily_cache")
os.makedirs(TWSE_CACHE_DIR, exist_ok=True)

# ---------------- 模型欄位 ----------------
MODEL_FEATURES = {
    "BIAS_signal": [
        'Close','Volume','5MV-Volume_BIAS','Close-3MA_BIAS','Close-5MA_BIAS','Close-10MA_BIAS',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
    "BBAND_MomentumSet": [
        'Close','Volume','BB_percent_b','Close_BB_MID_BIAS','BB_width_slope','BB_breakout_up','BB_cross_mid',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
    "KD_MomentumSet": [
        'Close','Volume','KD_diff_abs','K_slope','KD_bull_strong',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
    "MACD_StructureSet": [
        'Close','Volume','MACD_zero_cross','MACD_diff_sign','MACD_above_days','MACD_hist_increasing',
        'MACD_peak_breakout','MACD_extreme_high','MACD_extreme_low',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
    "MACD_MomentumSet": [
        'Close','Volume','MACD_diff_abs','MACD_hist_direction','MACD_hist_slope2','MACD_hist_peak','MACD_trend_regime',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
    "RSI_MomentumSet": [
        'Close','Volume','RSI_trend_slope3','RSI_peak','RSI_trend','RSI_zero_cross','RSI_extreme_high','RSI_extreme_low',
        '400_ratio','1000_ratio','PB','PE','Dividend yield','PS Ratio'
    ],
}
TARGET_TO_MODEL = {-1: 0, 0: 1, 1: 2}
MODEL_TO_TARGET = {v: k for k, v in TARGET_TO_MODEL.items()}

# ---------------- 參數 ----------------
def parse_args(argv: List[str]) -> Tuple[Optional[str], str]:
    if len(argv) == 2:
        s = argv[1].strip()
        if re.fullmatch(r"\d{3,6}", s):
            return None, s
        print("用法：python predict_daily.py 20250923 1101  或  python predict_daily.py 1101")
        sys.exit(1)
    if len(argv) == 3:
        d, st = argv[1].strip(), argv[2].strip()
        if not re.fullmatch(r"\d{8}", d):
            print("日期格式錯誤，請用 yyyymmdd"); sys.exit(1)
        if not re.fullmatch(r"\d{3,6}", st):
            print("股票代碼格式錯誤"); sys.exit(1)
        return d, st
    print("用法：python predict_daily.py 20250923 1101  或  python predict_daily.py 1101")
    sys.exit(1)

# ---------------- 週檔 ----------------
def load_weekly_full(stock: str) -> pd.DataFrame:
    fp = os.path.join(BASE_ALLRAWDATA, str(stock), f"{stock}.csv")
    if not os.path.exists(fp):
        raise FileNotFoundError(f"找不到週檔：{fp}")
    df = pd.read_csv(fp, encoding="utf-8-sig")
    if "Date" not in df.columns:
        raise ValueError(f"{fp} 缺少 Date 欄位")
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"]).sort_values("Date")
    # 去掉重複日期（保留最後一筆），避免 reindex duplicate 出錯
    df = df.drop_duplicates(subset=["Date"], keep="last").set_index("Date")
    return df

# ---------------- TWSE 抓檔（內建） ----------------
REQUEST_SLEEP_SEC = 0.8
RETRY = 3
CUTOFF_HOUR_LOCAL = 20  # 台北時間 20:00 後才把「今天」寫 CLOSED

COMMON_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    "Referer": "https://www.twse.com.tw/",
    "Connection": "keep-alive",
}

def _get_json(url: str, params: dict) -> dict:
    last_err = None
    for i in range(RETRY):
        try:
            r = requests.get(url, params=params, headers=COMMON_HEADERS, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_err = e
            time.sleep(0.8 + 0.4 * i)
    raise last_err

def _to_num(x):
    return pd.to_numeric(str(x).replace(",", "").replace("--", ""), errors="coerce")

def _save_csv(df: pd.DataFrame, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")

def _write_closed_marker(path_daily_closed: str, yyyymmdd: str):
    df = pd.DataFrame([{"日期": yyyymmdd, "交易所狀態": "CLOSED"}])
    _save_csv(df, path_daily_closed)

def _write_pending_marker(path_daily_pending: str, yyyymmdd: str):
    df = pd.DataFrame([{"日期": yyyymmdd, "交易所狀態": "PENDING"}])
    _save_csv(df, path_daily_pending)

# ========= 共用：從 DataFrame 抽出我們要的欄位，若缺則回空表 =========
def _extract_equity_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    code_col  = next((c for c in df.columns if "證券代號" in c), None)
    name_col  = next((c for c in df.columns if "證券名稱" in c), None)
    open_col  = next((c for c in df.columns if "開盤價"  in c), None)
    high_col  = next((c for c in df.columns if "最高價"  in c), None)
    low_col   = next((c for c in df.columns if "最低價"  in c), None)
    close_col = next((c for c in df.columns if "收盤價"  in c), None)
    vol_col   = next((c for c in df.columns if "成交股數" in c), None)

    keep = [code_col, name_col, open_col, high_col, low_col, close_col, vol_col]
    if any(c is None for c in keep):
        return pd.DataFrame(columns=["證券代號","證券名稱","Open","High","Low","Close","Volume(股)"])

    out = df[keep].copy()
    out.columns = ["證券代號","證券名稱","Open","High","Low","Close","Volume(股)"]
    for c in ["Open","High","Low","Close","Volume(股)"]:
        out[c] = out[c].map(_to_num)
    # 只留數字代碼（去掉權證/指數等）
    out = out[out["證券代號"].astype(str).str.match(r"^\d{3,6}$", na=False)]
    return out.reset_index(drop=True)

# ---- MI_INDEX（整體市場；加入 rwd tables 支援 + legacy 後退）----
def fetch_miindex(yyyymmdd: str) -> pd.DataFrame:
    rwd_url = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX"
    legacy_url = "https://www.twse.com.tw/exchangeReport/MI_INDEX"

    # 1) 先試 rwd：tables 陣列
    try:
        j = _get_json(rwd_url, {"date": yyyymmdd, "type": "ALL", "response": "json"})
        if isinstance(j.get("tables"), list) and j["tables"]:
            for tbl in j["tables"]:
                t_fields = tbl.get("fields") or []
                t_data   = tbl.get("data") or []
                if not t_fields or not t_data:
                    continue
                df_tbl = pd.DataFrame(t_data, columns=t_fields)
                out = _extract_equity_ohlcv(df_tbl)
                if not out.empty:
                    return out
        # 2) rwd 也可能在 data9/data8/data5/data
        data = j.get("data9") or j.get("data8") or j.get("data5") or j.get("data")
        fields = j.get("fields9") or j.get("fields8") or j.get("fields5") or j.get("fields")
        if data and fields:
            df = pd.DataFrame(data, columns=fields)
            out = _extract_equity_ohlcv(df)
            if not out.empty:
                return out
    except Exception:
        pass

    # 3) 退回 legacy
    try:
        j2 = _get_json(legacy_url, {"date": yyyymmdd, "type": "ALL", "response": "json"})
        data = j2.get("data9") or j2.get("data8") or j2.get("data5") or j2.get("data")
        fields = j2.get("fields9") or j2.get("fields8") or j2.get("fields5") or j2.get("fields")
        if data and fields:
            df = pd.DataFrame(data, columns=fields)
            out = _extract_equity_ohlcv(df)
            return out
    except Exception:
        pass

    # 全部失敗
    return pd.DataFrame(columns=["證券代號","證券名稱","Open","High","Low","Close","Volume(股)"])

def fetch_t86(yyyymmdd: str) -> pd.DataFrame:
    rwd_url = "https://www.twse.com.tw/rwd/zh/fund/T86"
    legacy_url = "https://www.twse.com.tw/fund/T86"
    try:
        j = _get_json(rwd_url, {"date": yyyymmdd, "selectType": "ALL", "response": "json"})
    except Exception:
        j = _get_json(legacy_url, {"date": yyyymmdd, "selectType": "ALL", "response": "json"})
    data = j.get("data"); fields = j.get("fields")
    if not data or not fields:
        return pd.DataFrame(columns=["證券代號","證券名稱","三大法人買賣超(千股)"])
    df = pd.DataFrame(data, columns=fields)
    code_col  = next((c for c in df.columns if "證券代號" in c), None)
    name_col  = next((c for c in df.columns if "證券名稱" in c), None)
    total_col = next((c for c in df.columns if ("三大法人" in c and "買賣超" in c)), None)
    keep = [code_col, name_col, total_col]
    if any(c is None for c in keep):
        return pd.DataFrame(columns=["證券代號","證券名稱","三大法人買賣超(千股)"])
    out = df[keep].copy()
    out.columns = ["證券代號","證券名稱","三大法人買賣超(千股)"]
    out["三大法人買賣超(千股)"] = out["三大法人買賣超(千股)"].map(_to_num) / 1000.0
    out = out[out["證券代號"].astype(str).str.match(r"^\d{3,6}$", na=False)]
    return out.reset_index(drop=True)

def _is_partial_daily(path: str) -> bool:
    """daily_*.csv 是否為 'partial'（OHLC 全 NaN 或缺欄位）"""
    try:
        df_head = pd.read_csv(path, nrows=200)
        ohlc_cols = [c for c in ["Open","High","Low","Close"] if c in df_head.columns]
        if len(ohlc_cols) < 4:
            return True
        return df_head[ohlc_cols].isna().all(axis=None)
    except Exception:
        return True

def _summarize_cache_state(date_strs: List[str]):
    print("[INFO] TWSE cache file status:")
    for d in date_strs:
        daily   = os.path.join(TWSE_CACHE_DIR, f"daily_{d}.csv")
        closed  = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__closed.csv")
        pending = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__pending.csv")
        if os.path.exists(daily):
            tag = "[OK]"
            if _is_partial_daily(daily): tag = "[PARTIAL]"
            print(f"  - {d}: daily {tag}")
        elif os.path.exists(closed):
            print(f"  - {d}: CLOSED [MARKET_CLOSED]")
        elif os.path.exists(pending):
            print(f"  - {d}: PENDING [NOT_PUBLISHED_YET]")
        else:
            print(f"  - {d}: NOT_EXISTS (pending fetch)")

def _retry_fetch_miindex(yyyymmdd: str, n_retry: int = 4, sleep_sec: float = 1.0) -> pd.DataFrame:
    last = None
    for i in range(n_retry):
        try:
            df = fetch_miindex(yyyymmdd)
            if not df.empty:
                return df
        except Exception as e:
            last = e
        time.sleep(sleep_sec)
    return pd.DataFrame() if last is None else pd.DataFrame()

def ensure_twse_cache_for_dates(date_strs: List[str]) -> None:
    """
    確保指定 YYYYMMDD 都有 daily_*.csv 或 __closed.csv / __pending.csv。
    若已存在 daily 但為 partial（OHLC 全 NaN），會嘗試重抓 MI_INDEX 以補齊（含多次重試）。
    """
    now_local = pd.Timestamp.now(tz="Asia/Taipei")
    today = now_local.date()
    cutoff_today = now_local.replace(hour=CUTOFF_HOUR_LOCAL, minute=0, second=0, microsecond=0)

    for d in date_strs:
        d_date = datetime.strptime(d, "%Y%m%d").date()
        daily_path   = os.path.join(TWSE_CACHE_DIR, f"daily_{d}.csv")
        closed_path  = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__closed.csv")
        pending_path = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__pending.csv")

        # 週末：不處理
        if d_date.weekday() >= 5:
            continue
        # 已有 CLOSED → 不處理
        if os.path.exists(closed_path):
            continue

        # 若已有 daily 且為 partial → 嘗試補齊 OHLC
        if os.path.exists(daily_path) and _is_partial_daily(daily_path):
            mi = _retry_fetch_miindex(d, n_retry=5, sleep_sec=1.2)
            if not mi.empty:
                try:
                    df_daily = pd.read_csv(daily_path, dtype={"證券代號": str})
                    mi2 = mi[["證券代號","Open","High","Low","Close","Volume(股)"]].copy()
                    df_m = pd.merge(df_daily, mi2, on="證券代號", how="left", suffixes=("","_mi"))
                    for col in ["Open","High","Low","Close","Volume(股)"]:
                        if f"{col}_mi" in df_m.columns:
                            df_m[col] = df_m[f"{col}_mi"].combine_first(df_m.get(col))
                            df_m.drop(columns=[f"{col}_mi"], inplace=True)
                    _save_csv(df_m, daily_path)
                    if os.path.exists(pending_path):
                        try:
                            os.remove(pending_path)
                        except Exception as e:
                            logger.warning(f"Failed to remove pending marker {pending_path}: {e}")
                except Exception as e:
                    logger.error(f"Failed to merge pending data for {d}: {e}")
            # 不論補成不成，這一輪不再繼續處理
            continue

        # 尚無 daily → 打 API 生成
        if not os.path.exists(daily_path):
            try:
                mi = fetch_miindex(d)
            except Exception as e:
                print(f"[WARN] MI_INDEX {d} fetch failed: {e}")
                mi = pd.DataFrame()
            time.sleep(REQUEST_SLEEP_SEC)
            try:
                t86 = fetch_t86(d)
            except Exception as e:
                print(f"[WARN] T86 {d} fetch failed: {e}")
                t86 = pd.DataFrame()

            if mi.empty and t86.empty:
                if d_date == today:
                    if now_local < cutoff_today: _write_pending_marker(pending_path, d)
                    else: _write_closed_marker(closed_path, d)
                elif d_date < today:
                    _write_closed_marker(closed_path, d)
                continue

            if mi.empty:
                merged = t86.copy()
                for c in ["Open","High","Low","Close","Volume(股)"]:
                    merged[c] = pd.NA
            elif t86.empty:
                merged = mi.copy()
                merged["三大法人買賣超(千股)"] = pd.NA
            else:
                merged = pd.merge(mi, t86[["證券代號","三大法人買賣超(千股)"]], on="證券代號", how="left")
            merged.insert(0, "日期", d)
            _save_csv(merged, daily_path)
            if os.path.exists(pending_path):
                try:
                    os.remove(pending_path)
                except Exception as e:
                    logger.warning(f"Failed to remove pending marker {pending_path}: {e}")

# ---------------- 讀 TWSE 快取（抽單一股票 O/H/L/C/V） ----------------
def load_twse_range_ohlcv_for_stock(stock: str, date_list: List[str]) -> pd.DataFrame:
    frames = []
    for d in date_list:
        daily   = os.path.join(TWSE_CACHE_DIR, f"daily_{d}.csv")
        closed  = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__closed.csv")
        pending = os.path.join(TWSE_CACHE_DIR, f"daily_{d}__pending.csv")
        if os.path.exists(closed) or os.path.exists(pending) or (not os.path.exists(daily)):
            continue
        df = pd.read_csv(daily, dtype={"證券代號": str})
        row = df[df["證券代號"] == str(stock)].copy()
        if row.empty:
            continue
        # 該股 OHLC 仍為 NaN（partial）→ 跳過這一天
        ohlc_cols = [c for c in ["Open","High","Low","Close"] if c in row.columns]
        if (len(ohlc_cols) < 4) or row[ohlc_cols].isna().all(axis=None):
            continue
        row["日期"] = pd.to_datetime(str(d), format="%Y%m%d")
        row.rename(columns={"日期":"Date"}, inplace=True)
        # Volume 欄位名稱統一
        vol_col = "Volume(股)" if "Volume(股)" in row.columns else ("成交股數" if "成交股數" in row.columns else None)
        keep = ["Date","Open","High","Low","Close"] + ([vol_col] if vol_col else [])
        row = row[keep]
        if vol_col and vol_col != "Volume(股)":
            row.rename(columns={vol_col: "Volume(股)"}, inplace=True)
        row.rename(columns={"Volume(股)":"Volume"}, inplace=True)
        frames.append(row)
    if not frames:
        return pd.DataFrame(columns=["Open","High","Low","Close","Volume"], index=pd.DatetimeIndex([], name="Date"))
    out = pd.concat(frames, ignore_index=True).sort_values("Date").set_index("Date")
    for c in ["Open","High","Low","Close","Volume"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    # 再保險：去重
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out

# ---------------- 技術指標（略） ----------------
def rolling_mean(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=1).mean()
def bias(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a - b) / b * 100.0
def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff(); gain = delta.clip(lower=0.0); loss = -delta.clip(upper=0.0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))
def kd_lines(high: pd.Series, low: pd.Series, close: pd.Series, n=9, m1=3, m2=3):
    ll = low.rolling(window=n, min_periods=1).min(); hh = high.rolling(window=n, min_periods=1).max()
    rsv = (close - ll) / (hh - ll).replace(0, np.nan) * 100
    k = rsv.ewm(alpha=1/m1, adjust=False).mean(); d = k.ewm(alpha=1/m2, adjust=False).mean()
    return k, d
def macd(close: pd.Series, fast=12, slow=26, signal=9):
    ema_f = close.ewm(span=fast, adjust=False).mean()
    ema_s = close.ewm(span=slow, adjust=False).mean()
    line  = ema_f - ema_s; sig = line.ewm(span=signal, adjust=False).mean()
    hist  = line - sig
    return line, sig, hist
def bollinger(close: pd.Series, window=20, num_std=2.0):
    mid = close.rolling(window, min_periods=1).mean()
    std = close.rolling(window, min_periods=1).std(ddof=0)
    return mid, std, mid + num_std*std, mid - num_std*std

def compute_all_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["return"] = out["Close"].pct_change() * 100.0
    for n in [3,5,10,20,60]:
        out[f"{n}MA"] = rolling_mean(out["Close"], n)
    out["5MV"] = rolling_mean(out["Volume"], 5)
    out["5MV-Volume_BIAS"] = bias(out["5MV"], out["Volume"])
    for n in [3,5,10,20,60]:
        out[f"Close-{n}MA_BIAS"] = bias(out["Close"], out[f"{n}MA"])
    for a,b in [(3,5),(3,10),(3,20),(3,60),(5,10),(5,20),(5,60),(10,20),(10,60)]:
        out[f"{a}MA-{b}MA_BIAS"] = bias(out[f"{a}MA"], out[f"{b}MA"])
    K, D = kd_lines(out["High"], out["Low"], out["Close"])
    out["K"], out["D"] = K, D
    out["KD_signal"] = np.where(out["K"] > out["D"], 1, -1)
    out["K_overbought"] = (out["K"] > 80).astype(int)
    out["K_oversold"]   = (out["K"] < 20).astype(int)
    out["K_minus_D"] = out["K"] - out["D"]; out["D_minus_K"] = out["D"] - out["K"]
    out["KD_diff_abs"] = (out["K"] - out["D"]).abs(); out["K_slope"] = out["K"].diff()
    out["KD_bull_strong"] = ((out["K"] > out["D"]) & (out["K"].diff() > 0) & (out["D"].diff() > 0)).astype(int)
    M, Msig, Mh = macd(out["Close"])
    out["MACD"], out["MACD_signal"], out["MACD_hist"] = M, Msig, Mh
    out["MACD_signal_cross"] = ((M - Msig).apply(np.sign) != (M - Msig).shift(1).apply(np.sign)).astype(int)
    out["MACD_diff_abs"] = (M - Msig).abs()
    out["MACD_hist_direction"] = np.sign(Mh.diff()).fillna(0).astype(int)
    out["MACD_hist_slope"] = Mh.diff(); out["MACD_hist_slope2"] = Mh.diff().rolling(2, min_periods=1).mean()
    out["MACD_hist_peak"] = ((Mh > Mh.shift(1)) & (Mh > Mh.shift(-1))).astype(int)
    out["MACD_trend_regime"] = np.where(M > 0, 1, np.where(M < 0, -1, 0))
    out["MACD_zero_cross"] = (M.apply(np.sign) != M.shift(1).apply(np.sign)).astype(int)
    out["MACD_diff_sign"]  = np.sign(M - Msig).fillna(0).astype(int)
    out["MACD_above_days"] = (M > 0).astype(int).rolling(10, min_periods=1).sum()
    out["MACD_hist_increasing"] = (Mh.diff() > 0).astype(int)
    out["MACD_peak_breakout"] = ((Mh > Mh.shift(1)) & (Mh.shift(1) > Mh.shift(2))).astype(int)
    out["MACD_extreme_high"] = (Mh > Mh.rolling(20, min_periods=1).max().shift(1)).astype(int)
    out["MACD_extreme_low"]  = (Mh < Mh.rolling(20, min_periods=1).min().shift(1)).astype(int)
    BB_MID, BB_STD, BB_UPPER, BB_LOWER = bollinger(out["Close"], window=20, num_std=2.0)
    out["BB_MID"], out["BB_STD"], out["BB_UPPER"], out["BB_LOWER"] = BB_MID, BB_STD, BB_UPPER, BB_LOWER
    out["Close_BB_MID_BIAS"] = bias(out["Close"], BB_MID)
    out["BB_width"] = BB_UPPER - BB_LOWER
    out["Close_above_upper"] = (out["Close"] > BB_UPPER).astype(int)
    out["Close_below_lower"] = (out["Close"] < BB_LOWER).astype(int)
    out["BB_narrow"] = (out["BB_width"] < out["BB_width"].rolling(20, min_periods=1).quantile(0.2)).astype(int)
    out["BB_narrow_consecutive"] = out["BB_narrow"].rolling(3, min_periods=1).sum()
    out["volatility_explodes"] = (out["BB_width"].diff() > 0).astype(int)
    out["BB_percent_b"] = (out["Close"] - BB_LOWER) / (BB_UPPER - BB_LOWER).replace(0, np.nan)
    out["BB_width_slope"] = out["BB_width"].diff()
    out["BB_breakout_up"] = ((out["Close"] > BB_UPPER) & (out["Close"].shift(1) <= BB_UPPER.shift(1))).astype(int)
    out["BB_cross_mid"] = ((out["Close"] - BB_MID).apply(np.sign) != (out["Close"].shift(1) - BB_MID.shift(1)).apply(np.sign)).astype(int)
    return out

# ---------------- 模型尋檔 ----------------
def _norm(s: str) -> str:
    return s.lower().replace("_","").replace("-","")
def find_model_file(stock: str, model_key: str) -> Optional[str]:
    base = os.path.join(BASE_ALLRAWDATA, str(stock))
    if not os.path.isdir(base): return None
    pats = glob.glob(os.path.join(base, "**", "*.pkl"), recursive=True) + \
           glob.glob(os.path.join(base, "**", "*.joblib"), recursive=True)
    if not pats: return None
    key_full = _norm(model_key)
    loose_map = {
        "BIAS_signal":"bias", "BBAND_MomentumSet":"bband", "KD_MomentumSet":"kd",
        "MACD_MomentumSet":"macdmomentum", "MACD_StructureSet":"macdstructure", "RSI_MomentumSet":"rsi",
    }
    for p in sorted(pats):
        if key_full in _norm(os.path.basename(p)): return p
    loose = loose_map.get(model_key, "")
    if loose:
        for p in sorted(pats):
            if loose in _norm(os.path.basename(p)): return p
    return None

def load_model_generic(path: str):
    try:
        from joblib import load as joblib_load
        return joblib_load(path)
    except Exception:
        import pickle
        with open(path, "rb") as f:
            return pickle.load(f)

# ---------------- 主流程 ----------------
def main():
    date_yyyymmdd, stock = parse_args(sys.argv)
    print("[INFO] PROJECT_ROOT =", PROJECT_ROOT)
    print("[INFO] AllRawData   =", BASE_ALLRAWDATA)
    print("[INFO] Parameters: stock =", stock, " | date =", (date_yyyymmdd or "latest/current week"))

    wk = load_weekly_full(stock)
    wk_funda_cols = ["PB","PE","Dividend yield","PS Ratio","g_value_400","g_value_1000"]
    for c in wk_funda_cols:
        if c not in wk.columns: wk[c] = np.nan

    # === 有指定日期 ===
    if date_yyyymmdd:
        target_date = pd.to_datetime(date_yyyymmdd, format="%Y%m%d", errors="coerce")
        if pd.isna(target_date):
            print("[ERROR] Invalid date format"); sys.exit(1)

        if target_date in wk.index:
            row_df = wk.loc[[target_date]].copy()
            x_row_date, source = target_date, "WEEKLY_ROW"
        else:
            last_wk_date = wk.index.max()
            if target_date <= last_wk_date:
                print(f"[ERROR] Date {date_yyyymmdd} not found in weekly file and is not newer than weekly data"); sys.exit(2)

            # 本週補檔（只補平日）
            wd = target_date.weekday()  # 0=Mon ... 6=Sun
            monday = (target_date - pd.Timedelta(days=wd)).date()
            need_dates = []
            cur = monday
            while cur <= target_date.date():
                if cur.weekday() < 5:
                    need_dates.append(cur.strftime("%Y%m%d"))
                cur += timedelta(days=1)

            ensure_twse_cache_for_dates(need_dates)
            _summarize_cache_state(need_dates)

            # 讀 last_wk_date+1 ~ target_date（週末會自動被跳過）
            date_list = pd.date_range(last_wk_date + pd.Timedelta(days=1), target_date, freq="D")
            date_strs = [dt.strftime("%Y%m%d") for dt in date_list]

            # 若目標日仍為 PENDING，先提醒
            pending_path = os.path.join(TWSE_CACHE_DIR, f"daily_{target_date.strftime('%Y%m%d')}__pending.csv")
            if os.path.exists(pending_path):
                print(f"[PENDING] Note: {target_date.date()} is currently PENDING (TWSE not published yet), skipping this date.")

            df_twse = load_twse_range_ohlcv_for_stock(stock, date_strs)
            if df_twse.empty:
                print(f"[ERROR] TWSE cache {last_wk_date.date()}~{target_date.date()} has no data for {stock} (possibly not published yet or market closed).")
                sys.exit(3)

            need_cols = ["Open","High","Low","Close","Volume"] + wk_funda_cols
            for c in need_cols:
                if c not in wk.columns: wk[c] = np.nan
            wk_tail = wk[need_cols].iloc[-250:].copy()

            # 合併週檔尾端 + 當週日檔
            base = pd.concat([wk_tail[["Open","High","Low","Close","Volume"]], df_twse], axis=0)
            base = base[~base.index.duplicated(keep="last")].sort_index()  # 去重一次
            funda = wk[wk_funda_cols].copy()
            funda = funda[~funda.index.duplicated(keep="last")]            # 再去重，避免 reindex 失敗
            funda = funda.reindex(base.index).ffill()
            feats_all = compute_all_features(base.join(funda, how="left"))

            if target_date not in feats_all.index:
                print(f"[ERROR] After recalculating features, still cannot find {date_yyyymmdd} (possibly not published yet / market closed)")
                sys.exit(4)

            row_df = feats_all.loc[[target_date]].copy()
            x_row_date, source = target_date, "TWSE_APPEND_RECALC"

    else:
        # === 未指定日期 → 直接用週檔最後一列 ===
        x_row_date = wk.index.max()
        row_df = wk.loc[[x_row_date]].copy()
        source = "WEEKLY_LAST"

    print(f"[INFO] Using trading date: {x_row_date.date()} (source: {source})")

    # ---- ensemble 權重 ----
    weights_path = os.path.join(BASE_ALLRAWDATA, str(stock), "ensemble_weights.json")
    weights = {}
    if os.path.exists(weights_path):
        try:
            with open(weights_path, "r", encoding="utf-8") as f:
                weights = json.load(f).get("weights", {})
        except Exception as e:
            print(f"[WARN] Failed to read ensemble_weights.json: {e} (using equal weights)"); weights = {}

    # ---- 載入模型 ----
    model_files: Dict[str, Optional[str]] = {k: find_model_file(stock, k) for k in MODEL_FEATURES}
    available = {k:v for k,v in model_files.items() if v}
    missing   = [k for k,v in model_files.items() if not v]
    if available:
        print("[INFO] Loaded model files:")
        for k,v in available.items(): print(f"   • {k}: {v}")
    if missing:
        print("[WARN] Cannot find the following model files (.pkl or .joblib):", missing)
    if not available:
        print(f"[ERROR] No available models. Please verify that AllRawData/{stock}/ has generated model files"); sys.exit(5)

    if not weights:
        weights = {k:1.0 for k in available.keys()}

    # ---- 預測 ----
    P_list, W_list = [], []
    for mname, mf in available.items():
        feats = MODEL_FEATURES[mname]
        for c in feats:
            if c not in row_df.columns: row_df[c] = np.nan
        X = row_df[feats].astype(float).fillna(row_df[feats].astype(float).median())
        try:
            clf = load_model_generic(mf)
            proba = clf.predict_proba(X.values)   # (1,3)
            P_list.append(proba[0]); W_list.append(float(weights.get(mname, 0.0)))
        except Exception as e:
            print(f"[WARN] {mname} load or prediction failed: {e} (skipping)")

    if not P_list:
        print("[ERROR] Cannot generate probability output from any model"); sys.exit(6)

    W_arr = np.array(W_list, dtype=float)
    if W_arr.sum() == 0: W_arr = np.ones_like(W_arr)
    W_arr = W_arr / W_arr.sum()
    P_arr = np.vstack(P_list)
    final_proba = (P_arr * W_arr[:,None]).sum(axis=0)
    pred_cls = int(final_proba.argmax())
    signal = int(MODEL_TO_TARGET[pred_cls])
    confidence = float(final_proba.max())
    print(f"[RESULT] Prediction: Date={x_row_date.date()}, Ticker={stock}, Signal={signal}, Confidence={confidence:.4f}")

    # ---- 追加寫檔（統一 Date 型別）----
    out_dir = os.path.join(BASE_ALLRAWDATA, str(stock)); os.makedirs(out_dir, exist_ok=True)
    out_csv = os.path.join(out_dir, f"{stock}_daily_signal.csv")

    out_row = pd.DataFrame([{
        "Date": pd.to_datetime(x_row_date),
        "Ticker": stock,
        "Signal": signal,
        "Confidence": confidence,
        "Close": float(row_df["Close"].iloc[-1]) if "Close" in row_df.columns else np.nan
    }])

    if os.path.exists(out_csv):
        old = pd.read_csv(out_csv)
        if "Date" in old.columns:
            old["Date"] = pd.to_datetime(old["Date"], errors="coerce")
        merged = pd.concat([old, out_row], ignore_index=True)
    else:
        merged = out_row

    merged = merged.dropna(subset=["Date"]).drop_duplicates(subset=["Date"]).sort_values("Date")
    merged["Date"] = merged["Date"].dt.strftime("%Y-%m-%d")
    merged.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print(f"[INFO] Written to: {out_csv}")

if __name__ == "__main__":
    main()
