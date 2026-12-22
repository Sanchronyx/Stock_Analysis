# -*- coding: utf-8 -*-
"""
前端使用說明（超簡版）
====================

1) 主要函式：
   - predict_signal(stock, date_yyyymmdd=None, mode="exact") -> int
        回傳 -1 / 0 / 1（與舊版相容）

   - predict_signal_text(stock, date_yyyymmdd=None, mode="exact") -> str
        回傳 "signal,confidence" 的字串（例如 "1,0.8735" 或 "0,0.421"）

   - predict_row_text(stock, date_yyyymmdd=None, mode="exact") -> str
        回傳整行 CSV 的純文字（含 Date/Ticker/Signal/Confidence/...）

2) 前端常用範例（Python）：
   from predict_core import predict_signal_text
   s = predict_signal_text("1101")             # 最新一列 -> "1,0.8735"
   s = predict_signal_text("1101", "20251001") # 指定日期 -> "0,0.56"

3) 終端機測試：
   # 僅輸出 -1/0/1（預設）
   python predict_core.py 1101

   # 指定日期（YYYYMMDD）：找不到就報錯（exact）
   python predict_core.py 1101 --date 20251001

   # 指定日期，找不到就用最後一列（latest）
   python predict_core.py 1101 --date 20251001 --mode latest

   # 直接輸出 "signal,confidence"
   python predict_core.py 1101 --sc
   python predict_core.py 1101 --date 20251001 --mode latest --sc

   # 輸出整行 CSV（不含表頭）
   python predict_core.py 1101 --text
"""

import os
import subprocess
import shlex
from typing import Optional, List, Tuple

import pandas as pd

# === 路徑依你的專案結構調整（預設：與本檔同層有 AllRawData/ 與 predict_daily.py）===
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
ALLRAWDATA   = os.path.join(PROJECT_ROOT, "AllRawData")

def _csv_path(stock: str) -> str:
    # 這個 daily_signal.csv 是 predict_daily.py 產出的彙總檔
    return os.path.join(ALLRAWDATA, str(stock), f"{stock}_daily_signal.csv")

def _run(cmd: str) -> None:
    """執行命令；失敗則拋出例外（把 stdout/stderr 帶出來好除錯）"""
    proc = subprocess.run(
        shlex.split(cmd),
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"predict_daily.py 執行失敗 (code={proc.returncode})\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )

def _ensure_row_generated(stock: str, date_yyyymmdd: Optional[str]) -> None:
    """呼叫 predict_daily.py 生成/更新 CSV。"""
    if date_yyyymmdd:
        _run(f"python predict_daily.py {date_yyyymmdd} {stock}")
    else:
        _run(f"python predict_daily.py {stock}")

def _read_csv_as_text(stock: str) -> pd.DataFrame:
    """
    以文字型別讀 CSV（dtype=str, keep_default_na=False）保留原格式（包含 %/科學記號等）。
    並盡量把 Date 正規化成 YYYY-MM-DD（能轉才轉）。
    """
    path = _csv_path(stock)
    if not os.path.exists(path):
        raise FileNotFoundError(f"找不到輸出檔：{path}")
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "Date" not in df.columns:
        raise RuntimeError("輸出檔缺少 Date 欄位")

    # 正規化日期顯示
    try:
        parsed = pd.to_datetime(df["Date"], errors="coerce")
        mask = parsed.notna()
        df.loc[mask, "Date"] = parsed[mask].dt.strftime("%Y-%m-%d")
    except Exception:
        pass

    if df.empty:
        raise RuntimeError("輸出檔是空的")
    return df

def _pick_row(df: pd.DataFrame, date_yyyymmdd: Optional[str], mode: str) -> pd.Series:
    """
    依 date + mode 選一列回傳（Series）。
      - exact: 指定日期找不到就 raise
      - latest: 指定日期找不到就回最後一列
      - date=None: 回最後一列
    """
    if date_yyyymmdd:
        want = pd.to_datetime(date_yyyymmdd, format="%Y%m%d", errors="coerce")
        if pd.isna(want):
            raise ValueError("date_yyyymmdd 格式錯誤，需 YYYYMMDD")
        want_str = want.strftime("%Y-%m-%d")
        hit = df[df["Date"] == want_str]
        if not hit.empty:
            return hit.iloc[-1]
        if mode == "latest":
            return df.iloc[-1]
        raise KeyError(f"CSV 裡找不到指定日期：{want_str}")
    return df.iloc[-1]

def _parse_signal_and_confidence(row: pd.Series) -> Tuple[int, str]:
    """
    從單列資料解析 signal 與 confidence。
    - Signal 轉 int（-1/0/1）
    - Confidence 以「原字串」回傳（不強制浮點轉型，保留格式）
    """
    if "Signal" not in row.index:
        raise RuntimeError('CSV 缺少 "Signal" 欄位')
    sig_raw = str(row["Signal"]).strip()
    try:
        signal = int(sig_raw)
    except Exception:
        raise RuntimeError(f'無法解析 Signal：{row.get("Signal")}')

    # Confidence 欄位可能來自各模型整合；若沒有則給空字串
    conf = ""
    for cand in ["Confidence", "confidence", "Prob", "prob", "score", "Score"]:
        if cand in row.index:
            conf = str(row[cand]).strip()
            break
    return signal, conf

# ========= 對外主函式 =========
def predict_signal(stock: str, date_yyyymmdd: Optional[str] = None, mode: str = "exact") -> int:
    """
    回傳 -1 / 0 / 1（與舊版相容）
    - stock: 股票代碼（例如 "1101"）
    - date_yyyymmdd: "YYYYMMDD"；不給則回最新
    - mode: "exact" 或 "latest"
    """
    _ensure_row_generated(stock, date_yyyymmdd)
    df  = _read_csv_as_text(stock)
    row = _pick_row(df, date_yyyymmdd, mode)
    signal, _ = _parse_signal_and_confidence(row)
    return signal

def predict_signal_text(stock: str, date_yyyymmdd: Optional[str] = None, mode: str = "exact") -> str:
    """
    回傳 "signal,confidence" 的字串（例： "1,0.8673" 或 "-1,0.55" 或 "0,"）
    若 CSV 無 Confidence 欄，逗號後會是空字串。
    """
    _ensure_row_generated(stock, date_yyyymmdd)
    df  = _read_csv_as_text(stock)
    row = _pick_row(df, date_yyyymmdd, mode)
    signal, conf = _parse_signal_and_confidence(row)
    return f"{signal},{conf}"

def predict_row_text(stock: str, date_yyyymmdd: Optional[str] = None, mode: str = "exact") -> str:
    """
    回傳一行純文字（不含表頭），用逗號分隔、完全依 CSV 欄位順序與原格式。
    例： "2025-09-30,1101,0,0.8673,24.0%"
    """
    _ensure_row_generated(stock, date_yyyymmdd)
    df  = _read_csv_as_text(stock)
    row = _pick_row(df, date_yyyymmdd, mode)
    cols = list(df.columns)
    return ",".join([("" if pd.isna(row[c]) else str(row[c])) for c in cols])

# =========（可選）提供一個簡單 CLI，方便單機測試 =========
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("stock", help="股票代碼，如 1101")
    ap.add_argument("--date", help="YYYYMMDD；不給則最新", default=None)
    ap.add_argument("--mode", choices=("exact","latest"), default="exact",
                    help="exact: 指定日找不到就報錯；latest: 找不到就取最後一列")
    ap.add_argument("--text", action="store_true",
                    help="輸出整行 CSV 文字；預設輸出 signal 整數")
    ap.add_argument("--sc", action="store_true",
                    help="輸出 'signal,confidence'（例如 1,0.86）")
    args = ap.parse_args()

    if args.text:
        print(predict_row_text(args.stock, args.date, args.mode))
    elif args.sc:
        print(predict_signal_text(args.stock, args.date, args.mode))
    else:
        print(predict_signal(args.stock, args.date, args.mode))
