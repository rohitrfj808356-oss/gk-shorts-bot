from pathlib import Path
import json
import numpy as np
import pandas as pd
import ccxt
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


def fetch_ohlcv_df(symbol: str = "BTC/USDT", timeframe: str = "1h", limit: int = 80) -> pd.DataFrame:
    ex = ccxt.binance({"enableRateLimit": True})
    bars = ex.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(bars, columns=["ts", "open", "high", "low", "close", "volume"])
    df["dt"] = pd.to_datetime(df["ts"], unit="ms")
    return df


def find_levels(df: pd.DataFrame):
    lows = df["low"].values
    highs = df["high"].values
    support = float(np.percentile(lows, 12))
    resistance = float(np.percentile(highs, 88))
    band = (resistance - support) * 0.045
    return support, resistance, band


def draw_candles(ax, df: pd.DataFrame):
    for i, row in df.iterrows():
        color = "#00e676" if row["close"] >= row["open"] else "#ff5252"
        ax.plot([i, i], [row["low"], row["high"]], color=color, linewidth=1.4, zorder=2)
        body_bottom = min(row["open"], row["close"])
        body_height = max(abs(row["close"] - row["open"]), (df["high"].max() - df["low"].min()) * 0.004)
        rect = Rectangle((i - 0.34, body_bottom), 0.68, body_height, facecolor=color, edgecolor=color, zorder=3)
        ax.add_patch(rect)


def draw_trendline(ax, df: pd.DataFrame, is_up: bool = True):
    x = np.arange(len(df))
    y = df["low"].values if is_up else df["high"].values
    idx = np.linspace(0, len(df) - 1, min(6, len(df))).astype(int)
    coef = np.polyfit(x[idx], y[idx], 1)
    line_y = coef[0] * x + coef[1]
    color = "#ffd000" if is_up else "#ff9100"
    ax.plot(x, line_y, color=color, linestyle="--", linewidth=2.2, zorder=4, label="Trendline")


def save_chart_image(df: pd.DataFrame, out_path: Path, title: str, support: float, resistance: float, band: float, mark_text: str = ""):
    df = df.reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 9), dpi=120)
    fig.patch.set_facecolor("#060f24")
    ax.set_facecolor("#091633")

    draw_candles(ax, df)

    # Support Zone (Green)
    ax.axhspan(support - band, support + band, color="#00e676", alpha=0.18, zorder=1)
    ax.axhline(support, color="#00e676", linewidth=2, linestyle="-", zorder=2)
    ax.text(1, support + band * 0.35, f"SUPPORT: {support:,.2f}", color="#00e676", fontsize=12, fontweight="bold")

    # Resistance Zone (Red)
    ax.axhspan(resistance - band, resistance + band, color="#ff5252", alpha=0.18, zorder=1)
    ax.axhline(resistance, color="#ff5252", linewidth=2, linestyle="-", zorder=2)
    ax.text(1, resistance + band * 0.35, f"RESISTANCE: {resistance:,.2f}", color="#ff5252", fontsize=12, fontweight="bold")

    # Trendline
    is_up = df["close"].iloc[-1] >= df["close"].iloc[0]
    draw_trendline(ax, df, is_up=is_up)

    if mark_text:
        ax.text(
            len(df) * 0.5,
            (support + resistance) * 0.5,
            mark_text,
            color="#ffd000",
            fontsize=22,
            fontweight="bold",
            ha="center",
            va="center",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#0d2252", edgecolor="#ffd000", linewidth=2.5),
            zorder=6,
        )

    ax.set_title(title, color="#ffffff", fontsize=18, fontweight="bold", pad=16)
    ax.tick_params(colors="#cbd5e1", labelsize=10)
    for spine in ax.spines.values():
        spine.set_color("#1e3a8a")
    ax.grid(color="#1e293b", linestyle=":", linewidth=0.8)

    plt.tight_layout()
    fig.savefig(str(out_path), facecolor=fig.get_facecolor())
    plt.close(fig)


def build_qna_charts(symbol: str = "BTC/USDT", timeframe: str = "1h", out_dir: Path = Path("temp_gk")) -> dict:
    out_dir.mkdir(exist_ok=True)
    df = fetch_ohlcv_df(symbol, timeframe=timeframe, limit=72)
    split = 58
    before_df = df.iloc[:split].copy()
    after_df = df.copy()

    support, resistance, band = find_levels(before_df)
    last_before = float(before_df["close"].iloc[-1])
    last_after = float(after_df["close"].iloc[-1])
    moved_up = last_after >= last_before

    before_path = out_dir / "qna_before.png"
    after_path = out_dir / "qna_after.png"

    save_chart_image(before_df, before_path, f"{symbol} ({timeframe}) — Aage Kya Hoga?", support, resistance, band, mark_text="?")
    verdict = "BREAKOUT / UP!" if moved_up else "BREAKDOWN / DOWN!"
    save_chart_image(after_df, after_path, f"{symbol} ({timeframe}) — Result: {verdict}", support, resistance, band, mark_text=verdict)

    pct_move = ((last_after - last_before) / last_before) * 100
    meta = {
        "symbol": symbol,
        "timeframe": timeframe,
        "support": round(support, 2),
        "resistance": round(resistance, 2),
        "verdict": verdict,
        "moved_up": moved_up,
        "pct_move": round(pct_move, 2),
        "before_img": str(before_path),
        "after_img": str(after_path),
    }
    (out_dir / "qna_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    info = build_qna_charts("BTC/USDT", "1h")
    print("CHARTS_READY:", info)