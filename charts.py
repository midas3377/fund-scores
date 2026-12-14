"""Plotly versions of the baseline charts.

Order on the page: year_chart, span_chart, decomposition_chart.
year_chart and span_chart share one style (_score_chart); span_chart covers
START_DATE to today and has no trendlines.
"""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

HEIGHT = 560
BASE_LAYOUT = dict(
    template="plotly_white",
    height=HEIGHT,
    hovermode="x unified",
    margin=dict(l=60, r=60, t=70, b=50),
    legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
)


def _trend(dates: pd.Series, values: pd.Series, full_dates: pd.DatetimeIndex) -> np.ndarray:
    x = dates.map(pd.Timestamp.toordinal).to_numpy(dtype=float)
    slope, intercept = np.polyfit(x, values.to_numpy(dtype=float), 1)
    return slope * full_dates.map(pd.Timestamp.toordinal).to_numpy(dtype=float) + intercept


def _score_chart(df: pd.DataFrame, settings: dict, title: str, x_range: list,
                 show_trend: bool, dtick: str, tickformat: str) -> go.Figure:
    """Sell Score + Smoothed Score (left axis), Adj Close (right axis), target line."""
    threshold = settings.get("threshold", 30)
    axis_max = settings.get("score_axis_max", 35)
    full_dates = pd.date_range(x_range[0], x_range[1], freq="D")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Score"], name="Sell Score",
                             line=dict(color="gray", dash="dot", width=2)))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["ScoreSmooth"], name="Smoothed Score",
                             line=dict(color="darkred", width=2.5)))

    adj = df["Adj Close"].astype(float)
    if show_trend:
        fig.add_trace(go.Scatter(x=full_dates, y=_trend(df["Date"], df["ScoreSmooth"], full_dates),
                                 name="Score Trend", line=dict(color="darkred", dash="dot", width=2),
                                 opacity=0.9, hoverinfo="skip"))
        adj_trend = _trend(df["Date"], adj, full_dates)
        fig.add_trace(go.Scatter(x=full_dates, y=adj_trend, name="Adj Close Trend", yaxis="y2",
                                 line=dict(color="blue", dash="dot", width=2), opacity=0.9,
                                 hoverinfo="skip"))
        y2_ref = float(adj_trend[-1])
    else:
        y2_ref = float(adj.max())

    fig.add_trace(go.Scatter(x=df["Date"], y=adj, name="Adj Close", yaxis="y2",
                             line=dict(color="blue", width=2)))

    # Same axis rule as baseline: bottom = 90% of min; top puts trend end (or max) mid-height
    y2_min = float(adj.min()) * 0.9
    y2_max = 2 * (y2_ref - y2_min) + y2_min

    # All-time high behind % of ATH: marker with its date, dashed line across to the price axis
    ath, ath_date = float(df["ATH"].iloc[-1]), df["ATH_Date"].iloc[-1]
    y2_max = max(y2_max, ath * 1.04)
    in_view = ath_date >= x_range[0]
    line_start = ath_date if in_view else x_range[0]
    fig.add_trace(go.Scatter(x=[line_start, x_range[1]], y=[ath, ath], name="All-Time High", yaxis="y2", showlegend=False,
                             mode="lines", line=dict(color="gray", dash="dash", width=1.5), hoverinfo="skip"))
    label = f"ATH ${ath:,.2f} on {ath_date:%m/%d/%Y}"
    if in_view:
        fig.add_trace(go.Scatter(x=[ath_date], y=[ath], yaxis="y2", mode="markers", showlegend=False,
                                 hoverinfo="skip", cliponaxis=False,
                                 marker=dict(color="#f5b83d", size=11, line=dict(color="blue", width=1.5))))
    else:
        label += " (before this chart)"
    late = in_view and ath_date > x_range[0] + (x_range[1] - x_range[0]) / 2
    fig.add_annotation(x=line_start, y=ath, yref="y2", text=label, showarrow=False, yanchor="bottom",
                       yshift=6, xanchor="right" if late else "left", font=dict(color="dimgray", size=12))

    smooth_max = float(df["ScoreSmooth"].max())
    y1_max = axis_max if smooth_max <= axis_max else 5 * math.ceil(smooth_max / 5)

    fig.add_hline(y=threshold, line=dict(color="darkgreen", dash="dash", width=2))
    fig.add_annotation(x=x_range[0] + pd.Timedelta(days=6), y=threshold, text="Target Score",
                       showarrow=False, yshift=12, xanchor="left",
                       font=dict(color="darkgreen", size=13))

    fig.update_layout(
        **BASE_LAYOUT,
        title=dict(text=f"<b>{title}</b>"),
        xaxis=dict(range=x_range, dtick=dtick, tickformat=tickformat, hoverformat="%m/%d/%Y"),
        yaxis=dict(title=dict(text="Sell Score", font=dict(color="darkred")),
                   range=[0, y1_max], dtick=5, tickfont=dict(color="darkred")),
        yaxis2=dict(title=dict(text="Adj Close ($)", font=dict(color="blue")),
                    overlaying="y", side="right", range=[y2_min, y2_max],
                    tickfont=dict(color="blue"), showgrid=False, tickprefix="$", hoverformat=",.2f"),
    )
    return fig


def year_chart(df: pd.DataFrame, ticker: str, settings: dict) -> go.Figure:
    """Current-year Sell Score chart (baseline's last chart, shown first)."""
    # Year of the latest data: on Jan 1 (no new-year data yet) this is the prior year
    plot_year = df["Date"].max().year
    df_year = df[df["Date"].dt.year == plot_year]
    show_trend = df_year["Date"].max() >= pd.Timestamp(plot_year, 2, 1) and len(df_year) >= 2
    fig = _score_chart(
        df_year, settings,
        title=f"Sell Score for {ticker} — {df_year['Date'].max():%m/%d/%Y}",
        x_range=[pd.Timestamp(plot_year, 1, 1), pd.Timestamp(plot_year, 12, 31)],
        show_trend=show_trend, dtick="M1", tickformat="%m/%d",
    )
    # Default yearly sale date (see coefficients_review.md)
    sale = pd.Timestamp(plot_year, 12, 22)
    fig.add_shape(type="line", x0=sale, x1=sale, y0=0, y1=1, yref="paper",
                  line=dict(color="dimgray", dash="dot", width=2))
    fig.add_annotation(x=sale, y=1, yref="paper", text="Default sale<br>Dec 22", showarrow=False,
                       xanchor="right", yanchor="top", xshift=-4, font=dict(color="dimgray", size=12))
    return fig


def span_chart(df: pd.DataFrame, ticker: str, settings: dict) -> go.Figure:
    """Same as year_chart over START_DATE → latest data, without trendlines."""
    first, last = df["Date"].min(), df["Date"].max()
    return _score_chart(
        df, settings,
        title=f"Sell Score for {ticker} since {first:%m/%d/%Y} — {last:%m/%d/%Y}",
        x_range=[pd.Timestamp(first.year, 1, 1), last + pd.Timedelta(days=7)],
        show_trend=False, dtick="M3", tickformat="%m/%y",
    )


def decomposition_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """The 5 weighted terms (baseline plot 2)."""
    fig = go.Figure()
    # Stacked hatched areas: Price from 0, Time on top of Price.
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Term_Price"], name="Price (Ratio to Peak)",
                             fill="tozeroy", mode="lines", line=dict(color="#1f77b4", width=1),
                             fillcolor="rgba(0,0,0,0)",
                             fillpattern=dict(shape="/", fgcolor="#1f77b4", fgopacity=0.6)))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Term_Price"] + df["Term_Time"],
                             customdata=df["Term_Time"], name="Time (Year Bias)",
                             hovertemplate="%{customdata:.2f}",
                             fill="tonexty", mode="lines", line=dict(color="#ff7f0e", width=1),
                             fillcolor="rgba(0,0,0,0)",
                             fillpattern=dict(shape="\\", fgcolor="#ff7f0e", fgopacity=0.6)))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Term_Velocity"], name="Velocity Term",
                             line=dict(color="green", width=1.5)))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Term_Acceleration"], name="Acceleration Term",
                             line=dict(color="purple", width=1.5)))
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Term_Jerk"], name="Jerk Term",
                             line=dict(color="black", dash="dot", width=1.5)))
    fig.add_hline(y=0, line=dict(color="black", width=1))
    fig.update_layout(
        **BASE_LAYOUT,
        title=dict(text=f"<b>{ticker}: Decomposition of Score Drivers</b>"),
        xaxis=dict(hoverformat="%m/%d/%Y"),
        yaxis=dict(title=dict(text="Score Contribution")),
    )
    return fig


MA_COLORS = {5: "#17becf", 10: "#f28e2b", 20: "#59a14f", 50: "#b07aa1", 100: "#e15759"}


def ma_adx_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Trailing year: Adj Close, moving averages, all-time high; ADX / +DI / -DI below."""
    last_date = df["Date"].max()
    start = last_date - pd.DateOffset(years=1)
    d = df[df["Date"] >= start]
    last = d.iloc[-1]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28],
                        vertical_spacing=0.07)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["Adj Close"], name="Adj Close",
                             line=dict(color="blue", width=2.5)), row=1, col=1)
    for w, color in MA_COLORS.items():
        fig.add_trace(go.Scatter(x=d["Date"], y=d[f"MA{w}"], name=f"{w}-day avg",
                                 line=dict(color=color, width=1.6)), row=1, col=1)

    ath, ath_date = float(last["ATH"]), last["ATH_Date"]
    label = f"ATH ${ath:,.2f} on {ath_date:%m/%d/%Y}"
    if ath_date >= start:
        fig.add_trace(go.Scatter(x=[ath_date], y=[ath], mode="markers", showlegend=False,
                                 hoverinfo="skip", cliponaxis=False,
                                 marker=dict(color="#f5b83d", size=11, line=dict(color="blue", width=1.5))),
                      row=1, col=1)
        late = ath_date > start + (last_date - start) / 2
        fig.add_annotation(x=ath_date, y=ath, text=label, showarrow=False, yanchor="bottom", yshift=8,
                           xanchor="right" if late else "left", font=dict(color="dimgray", size=12),
                           row=1, col=1)
    else:
        fig.add_annotation(x=0, xref="x domain", y=1, yref="y domain", text=label + " (before this chart)",
                           showarrow=False, xanchor="left", yanchor="top", font=dict(color="dimgray", size=12))

    fig.add_trace(go.Scatter(x=d["Date"], y=d["ADX"], name="ADX",
                             line=dict(color="black", width=2)), row=2, col=1)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["+DI"], name="+DI",
                             line=dict(color="#2ca02c", width=1.5)), row=2, col=1)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["-DI"], name="−DI",
                             line=dict(color="#d62728", width=1.5)), row=2, col=1)
    fig.add_hline(y=25, line=dict(color="gray", dash="dot", width=1), row=2, col=1,
                  annotation_text="25", annotation_position="right")

    fig.update_layout(
        template="plotly_white", height=760, hovermode="x unified", hoversubplots="axis",
        title=dict(text=f"<b>{ticker}: Moving Averages and ADX, Trailing Year</b>"),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        margin=dict(l=60, r=60, t=90, b=50),
        meta={"readout": True},  # page script shows the daily values in a fixed box (upper left)
    )
    for t in fig.data:  # no floating hover label; hover events still drive the fixed box
        if t.hoverinfo != "skip":
            t.hoverinfo = "none"
    fig.update_xaxes(showspikes=True, spikemode="across", spikesnap="cursor", spikethickness=1,
                     spikecolor="gray", spikedash="dot")
    fig.update_xaxes(dtick="M1", tickformat="%m/%y", hoverformat="%m/%d/%Y", showticklabels=True,
                     range=[start, last_date + pd.Timedelta(days=5)])
    # price labels on both sides: a right-hand axis given the same fixed range as the left one
    # (the page script keeps them in step when zooming)
    vals = d[["Adj Close"] + [f"MA{w}" for w in MA_COLORS]].to_numpy().ravel()
    lo, hi = float(np.nanmin(vals)), max(float(np.nanmax(vals)), ath if ath_date >= start else 0)
    pad = (hi - lo) * 0.05
    y_range = [lo - pad, hi + pad]
    fig.update_yaxes(title_text="Adj Close ($)", tickprefix="$", range=y_range, row=1, col=1)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["Adj Close"], name="price (right axis)", yaxis="y3", xaxis="x",
                             showlegend=False, hoverinfo="skip", line=dict(width=0), opacity=0))
    fig.update_layout(yaxis3=dict(overlaying="y", anchor="x", side="right", range=y_range,
                                  tickprefix="$", showgrid=False, zeroline=False))
    fig.update_yaxes(title_text="ADX / DI", row=2, col=1,
                     range=[0, 100] if bool(last["OnePrice"]) else None)
    return fig


PCT_ATH_COLOR = "#7b3fa0"   # % of ATH line (new series; purple so it can't be confused with price)
YEAR_START_COLOR = "#2b2b2b"
# Overview "% of ATH" colors, reused as faint bands behind the % line
ATH_BANDS = [(97, None, "#d8f0dc"), (94, 97, "#fff1bf"), (None, 94, "#f6d6d6")]


def ath_pct_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Trailing year: % of ATH (left), Adj Close (right) with start-of-year and ATH markers."""
    last_date = df["Date"].max()
    start = last_date - pd.DateOffset(years=1)
    d = df[df["Date"] >= start]
    last = d.iloc[-1]
    adj = d["Adj Close"].astype(float)
    pct = 100 * adj / d["ATH"].astype(float)
    x_end = last_date + pd.Timedelta(days=5)

    fig = go.Figure()
    # faint bands matching the Overview colors (>= 97 green, 94-97 yellow, < 94 red) on the % axis
    p_lo = max(0.0, float(pct.min()) - 1.5)
    p_hi = 100.8
    for lo, hi, color in ATH_BANDS:
        y0, y1 = (p_lo if lo is None else lo), (p_hi if hi is None else hi)
        if y1 > p_lo and y0 < p_hi:
            fig.add_hrect(y0=max(y0, p_lo), y1=min(y1, p_hi), yref="y", fillcolor=color,
                          opacity=0.45, line_width=0, layer="below")

    fig.add_trace(go.Scatter(x=d["Date"], y=adj, name="Adj Close", yaxis="y2",
                             line=dict(color="blue", width=2.5)))
    fig.add_trace(go.Scatter(x=d["Date"], y=pct.round(2), name="% of ATH", meta="pct",
                             line=dict(color=PCT_ATH_COLOR, width=1.6)))

    # Start of the current year: last close on or before Jan 1 (markets are closed Jan 1)
    jan1 = pd.Timestamp(last_date.year, 1, 1)
    prior = d[d["Date"] <= jan1]
    if prior.empty:
        prior = d.iloc[:1]
    y0_row = prior.iloc[-1]
    y0_date, y0_px = y0_row["Date"], float(y0_row["Adj Close"])
    ytd = 100 * (float(last["Adj Close"]) / y0_px - 1)
    fig.add_trace(go.Scatter(x=[y0_date], y=[y0_px], yaxis="y2", mode="markers", showlegend=False, hoverinfo="skip",
                             cliponaxis=False,
                             marker=dict(symbol="diamond", color="white", size=11,
                                         line=dict(color=YEAR_START_COLOR, width=2))))
    fig.add_annotation(x=y0_date, y=y0_px, yref="y2", text=f"Jan 1 {last_date.year}: ${y0_px:,.2f} "
                       f"({y0_date:%m/%d/%Y} close) · YTD {ytd:+.1f}%",
                       showarrow=False, yanchor="top", yshift=-10, xanchor="left",
                       font=dict(color=YEAR_START_COLOR, size=12))

    # Most recent all-time high: gold dot, label, dashed gray line across to later dates
    ath, ath_date = float(last["ATH"]), last["ATH_Date"]
    in_view = ath_date >= start
    line_start = ath_date if in_view else start
    fig.add_trace(go.Scatter(x=[line_start, x_end], y=[ath, ath], yaxis="y2", showlegend=False, mode="lines",
                             line=dict(color="gray", dash="dash", width=1.5), hoverinfo="skip"))
    label = f"ATH ${ath:,.2f} on {ath_date:%m/%d/%Y}"
    if in_view:
        fig.add_trace(go.Scatter(x=[ath_date], y=[ath], yaxis="y2", mode="markers", showlegend=False,
                                 hoverinfo="skip", cliponaxis=False,
                                 marker=dict(color="#f5b83d", size=11, line=dict(color="blue", width=1.5))))
    else:
        label += " (before this chart)"
    late = in_view and ath_date > start + (last_date - start) / 2
    fig.add_annotation(x=line_start, y=ath, yref="y2", text=label, showarrow=False, yanchor="bottom", yshift=6,
                       xanchor="right" if late else "left", font=dict(color="dimgray", size=12))

    lo, hi = float(adj.min()), max(float(adj.max()), ath)
    pad = (hi - lo) * 0.06
    ticks = dict(ticks="outside", ticklen=6, showline=True, linecolor="#999")
    fig.update_layout(
        template="plotly_white", height=560, hovermode="x unified",
        title=dict(text=f"<b>{ticker}: Price and % of All-Time High, Trailing Year</b>"),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        margin=dict(l=60, r=60, t=90, b=50),
        meta={"readout": True},
        xaxis=dict(range=[start, x_end], dtick="M1", tickformat="%m/%y", hoverformat="%m/%d/%Y",
                   showspikes=True, spikemode="across", spikesnap="cursor", spikethickness=1,
                   spikecolor="gray", spikedash="dot", **ticks),
        yaxis=dict(title=dict(text="% of ATH", font=dict(color=PCT_ATH_COLOR)),
                   tickfont=dict(color=PCT_ATH_COLOR), ticksuffix="%", tickformat=".0f",
                   range=[p_lo, p_hi], **ticks, tickcolor=PCT_ATH_COLOR,
                   minor=dict(ticks="outside", ticklen=3, tickcolor=PCT_ATH_COLOR, showgrid=False)),
        yaxis2=dict(title=dict(text="Adj Close ($)", font=dict(color="blue")), tickfont=dict(color="blue"),
                    overlaying="y", side="right", tickprefix="$", tickmode="auto", showgrid=False,
                    range=[lo - pad, hi + pad * 1.5], **ticks, tickcolor="blue",
                    minor=dict(ticks="outside", ticklen=3, tickcolor="blue", showgrid=False)),
    )
    for t in fig.data:  # no floating hover label; the page shows values in a fixed box
        if t.hoverinfo != "skip":
            t.hoverinfo = "none"
    return fig



SWING_UP, SWING_DOWN = "#1f8fe5", "#f47b20"   # blue / orange as in the Visual Capitalist cycle chart


def swings(px: list, thresh: float) -> list:
    """Split prices into alternating up/down legs (start, end, +1/-1); a leg ends at its extreme once
    price reverses by thresh from it. The last leg is the current one, still open."""
    legs, start, ext, direction = [], 0, 0, 0
    for i in range(1, len(px)):
        if direction == 0:  # wait for the first move of thresh from the starting price
            if px[i] >= px[0] * (1 + thresh):
                direction, ext = 1, i
            elif px[i] <= px[0] * (1 - thresh):
                direction, ext = -1, i
            continue
        if direction == 1:
            if px[i] >= px[ext]:
                ext = i
            elif px[i] <= px[ext] * (1 - thresh):
                legs.append((start, ext, 1))
                start, direction, ext = ext, -1, i
        else:
            if px[i] <= px[ext]:
                ext = i
            elif px[i] >= px[ext] * (1 + thresh):
                legs.append((start, ext, -1))
                start, direction, ext = ext, 1, i
    if direction == 0:
        direction = 1 if px[-1] >= px[0] else -1
    legs.append((start, len(px) - 1, direction))
    return legs


def swing_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Trailing year as up/down swings, each restarting at 0% (market-cycle style)."""
    last_date = df["Date"].max()
    d = df[df["Date"] >= last_date - pd.DateOffset(years=1)].reset_index(drop=True)
    thresh = float(df["SwingThresh"].iloc[-1])
    dates, px = d["Date"].tolist(), d["Adj Close"].astype(float).tolist()
    legs = swings(px, thresh)
    rets = [[100 * (p / px[s] - 1) for p in px[s:e + 1]] for s, e, _ in legs]
    max_abs = max(abs(r[-1]) for r in rets) or 1
    span = max(max(abs(v) for v in r) for r in rets)

    fig = go.Figure()
    stats = {1: [], -1: []}
    for n, ((s, e, sign), seg_r) in enumerate(zip(legs, rets)):
        is_open = n == len(legs) - 1
        seg_d = dates[s:e + 1]
        color = SWING_UP if sign == 1 else SWING_DOWN
        ret, days = seg_r[-1], (seg_d[-1] - seg_d[0]).days
        avg = sum(seg_r) / len(seg_r)
        if not is_open:
            stats[sign].append((ret, days))
        fig.add_trace(go.Scatter(
            x=seg_d, y=seg_r, mode="lines", fill="tozeroy", line=dict(color=color, width=1.2),
            fillcolor=color, opacity=0.55 if is_open else 1, showlegend=False,
            hovertemplate=f"%{{x|%m/%d/%Y}}: %{{y:+.1f}}% since {seg_d[0]:%m/%d/%Y}<extra></extra>"))
        size = 14 + 34 * (abs(ret) / max_abs) ** 0.5
        kind = "Up" if sign == 1 else "Down"
        fig.add_trace(go.Scatter(
            x=[seg_d[-1]], y=[ret], mode="markers+text", showlegend=False, cliponaxis=False,
            marker=dict(size=size, color="white" if is_open else color, line=dict(color=color, width=2)),
            text=[f"{ret:+.1f}%"], textposition="top center" if sign == 1 else "bottom center",
            textfont=dict(size=11, color="#333"),
            hovertemplate=(f"{kind} swing{' (so far)' if is_open else ''}: {ret:+.1f}% over {days} days"
                           f"<br>{seg_d[0]:%m/%d/%Y} → {seg_d[-1]:%m/%d/%Y}"
                           f"<br>average {avg:+.1f}% vs. swing start<extra></extra>")))
    fig.add_hline(y=0, line=dict(color="#555", width=1))
    summary = []
    for sign, name in ((1, "Up swings"), (-1, "Down swings")):
        if stats[sign]:
            r = sum(x for x, _ in stats[sign]) / len(stats[sign])
            dd = sum(x for _, x in stats[sign]) / len(stats[sign])
            dot = SWING_UP if sign == 1 else SWING_DOWN
            summary.append(f"<span style='color:{dot}'>●</span> {name}: "
                           f"{len(stats[sign])}, avg {r:+.1f}% over {dd:.0f} days")
    fig.add_annotation(xref="paper", yref="paper", x=0.01, y=0.02, xanchor="left", yanchor="bottom",
                       showarrow=False, align="left", bgcolor="rgba(255,255,255,0.85)",
                       bordercolor="#ccc", borderwidth=1, font=dict(size=11),
                       text="<br>".join(summary + ["Hollow bubble = current swing, still open"]))
    ticks = dict(ticks="outside", ticklen=6, showline=True, linecolor="#999")
    fig.update_layout(
        template="plotly_white", height=520, hovermode="closest",
        title=dict(text=f"<b>{ticker}: Up and Down Swings (≥{thresh:.1%} reversal), Trailing Year</b>"),
        margin=dict(l=60, r=40, t=70, b=50),
        xaxis=dict(range=[dates[0], last_date + pd.Timedelta(days=10)], dtick="M1", tickformat="%m/%y", **ticks),
        yaxis=dict(title="Return since swing start", ticksuffix="%", zeroline=False,
                   range=[-span * 1.35, span * 1.35], **ticks),
    )
    return fig


BAND_BAR = {"high": "#4caf6a", "mid": "#e6b422", "low": "#8b1a1a"}   # Overview % of ATH colors


def ath_dist_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Cumulative distribution of daily % of ATH over the trailing year:
    for each level, the share of trading days at or below it."""
    last_date = df["Date"].max()
    d = df[df["Date"] >= last_date - pd.DateOffset(years=1)]
    pct = (100 * d["Adj Close"].astype(float) / d["ATH"].astype(float)).clip(upper=100).to_numpy()
    n = len(pct)
    xs = np.sort(pct)
    ys = 100 * np.arange(1, n + 1) / n          # share of days at or below each value
    lo = math.floor(xs[0]) - 0.5

    fig = go.Figure()
    # background bands in the Overview colors (< 94 red, 94-97 yellow, >= 97 green)
    for x0, x1, color in ((lo, 94, "#f6d6d6"), (94, 97, "#fff1bf"), (97, 100.5, "#d8f0dc")):
        if x1 > lo:
            fig.add_vrect(x0=max(x0, lo), x1=x1, fillcolor=color, opacity=0.45, line_width=0, layer="below")
    fig.add_trace(go.Scatter(
        x=np.concatenate([[lo], xs]), y=np.concatenate([[0], ys]), mode="lines", line_shape="hv",
        line=dict(color=PCT_ATH_COLOR, width=2.5), showlegend=False,
        hovertemplate="%{y:.1f}% of days at or below %{x:.1f}% of ATH<extra></extra>"))

    today = float(pct[-1])
    share = 100 * float((pct <= today).mean())
    fig.add_vline(x=today, line=dict(color=PCT_ATH_COLOR, dash="dash", width=1.5))
    fig.add_trace(go.Scatter(x=[today], y=[share], mode="markers", showlegend=False, cliponaxis=False,
                             marker=dict(color="white", size=11, line=dict(color=PCT_ATH_COLOR, width=2.5)),
                             hovertemplate=f"Today {today:.1f}% of ATH: {share:.0f}% of days were at or below"
                                           "<extra></extra>"))
    right = today > (lo + 100) / 2
    fig.add_annotation(x=today, y=share, text=f"Today {today:.1f}%<br>{share:.0f}% of days at or below",
                       showarrow=False, xanchor="right" if right else "left", xshift=-10 if right else 10,
                       yanchor="bottom", yshift=4, align="right" if right else "left",
                       font=dict(color=PCT_ATH_COLOR, size=12), bgcolor="rgba(255,255,255,0.8)")

    high, mid = 100 * (pct >= 97).mean(), 100 * ((pct >= 94) & (pct < 97)).mean()
    fig.add_annotation(xref="paper", yref="paper", x=0.01, y=0.98, xanchor="left", yanchor="top",
                       showarrow=False, align="left", bgcolor="rgba(255,255,255,0.85)",
                       bordercolor="#ccc", borderwidth=1, font=dict(size=11),
                       text=(f"<span style='color:{BAND_BAR['high']}'>■</span> ≥ 97%: {high:.0f}% of days<br>"
                             f"<span style='color:{BAND_BAR['mid']}'>■</span> 94–97%: {mid:.0f}%<br>"
                             f"<span style='color:{BAND_BAR['low']}'>■</span> < 94%: {100 - high - mid:.0f}%<br>"
                             f"{n} trading days"))
    ticks = dict(ticks="outside", ticklen=6, showline=True, linecolor="#999")
    fig.update_layout(
        template="plotly_white", height=460, hovermode="closest",
        title=dict(text=f"<b>{ticker}: Cumulative Distribution of % of ATH, Trailing Year</b>"),
        margin=dict(l=60, r=40, t=70, b=55), meta={"norange": True},
        xaxis=dict(title="% of ATH", ticksuffix="%", range=[lo, 100.5], **ticks,
                   minor=dict(ticks="outside", ticklen=3, dtick=0.5, showgrid=False)),
        yaxis=dict(title="% of days at or below", ticksuffix="%", range=[0, 102], dtick=20, **ticks,
                   minor=dict(ticks="outside", ticklen=3, dtick=10, showgrid=False)),
    )
    return fig


def price_dist_chart(df: pd.DataFrame, ticker: str) -> go.Figure:
    """Cumulative distribution of daily Adj Close over the trailing year:
    for each price, the share of trading days that closed at or below it.
    Background bands use the Overview colors measured against today's all-time high."""
    last_date = df["Date"].max()
    d = df[df["Date"] >= last_date - pd.DateOffset(years=1)]
    px = d["Adj Close"].astype(float).to_numpy()
    n = len(px)
    xs = np.sort(px)
    ys = 100 * np.arange(1, n + 1) / n
    ath = float(df["ATH"].iloc[-1])
    span = xs[-1] - xs[0]
    lo, hi = xs[0] - 0.03 * span, max(xs[-1], ath) + 0.03 * span
    b94, b97 = 0.94 * ath, 0.97 * ath

    fig = go.Figure()
    for x0, x1, color in ((lo, b94, "#f6d6d6"), (b94, b97, "#fff1bf"), (b97, hi, "#d8f0dc")):
        if x1 > lo and x0 < hi:
            fig.add_vrect(x0=max(x0, lo), x1=min(x1, hi), fillcolor=color, opacity=0.45,
                          line_width=0, layer="below")
    fig.add_trace(go.Scatter(
        x=np.concatenate([[lo], xs]), y=np.concatenate([[0], ys]), mode="lines", line_shape="hv",
        line=dict(color="blue", width=2.5), showlegend=False,
        hovertemplate="%{y:.1f}% of days closed at or below $%{x:,.2f}<extra></extra>"))

    # all-time high (gold), if it falls inside the plotted range
    if ath <= hi:
        fig.add_vline(x=ath, line=dict(color="#b8860b", dash="dot", width=1.5))
        fig.add_annotation(x=ath, y=0, yref="paper", text=f"ATH ${ath:,.2f}", showarrow=False,
                           xanchor="right", xshift=-4, yanchor="bottom", yshift=4,
                           font=dict(color="#8a6508", size=11), bgcolor="rgba(255,255,255,0.8)")

    today = float(px[-1])
    share = 100 * float((px <= today).mean())
    fig.add_vline(x=today, line=dict(color="blue", dash="dash", width=1.5))
    fig.add_trace(go.Scatter(x=[today], y=[share], mode="markers", showlegend=False, cliponaxis=False,
                             marker=dict(color="white", size=11, line=dict(color="blue", width=2.5)),
                             hovertemplate=f"Today ${today:,.2f}: {share:.0f}% of days closed at or below"
                                           "<extra></extra>"))
    right = today > (lo + hi) / 2
    fig.add_annotation(x=today, y=share, text=f"Today ${today:,.2f}<br>{share:.0f}% of days at or below",
                       showarrow=False, xanchor="right" if right else "left", xshift=-10 if right else 10,
                       yanchor="bottom", yshift=4, align="right" if right else "left",
                       font=dict(color="blue", size=12), bgcolor="rgba(255,255,255,0.8)")

    high, mid = 100 * (px >= b97).mean(), 100 * ((px >= b94) & (px < b97)).mean()
    fig.add_annotation(xref="paper", yref="paper", x=0.01, y=0.98, xanchor="left", yanchor="top",
                       showarrow=False, align="left", bgcolor="rgba(255,255,255,0.85)",
                       bordercolor="#ccc", borderwidth=1, font=dict(size=11),
                       text=(f"Low ${xs[0]:,.2f} · median ${float(np.median(px)):,.2f} · high ${xs[-1]:,.2f}<br>"
                             f"<span style='color:{BAND_BAR['high']}'>■</span> ≥ ${b97:,.2f} (97% of ATH): {high:.0f}% of days<br>"
                             f"<span style='color:{BAND_BAR['mid']}'>■</span> ${b94:,.2f}–${b97:,.2f}: {mid:.0f}%<br>"
                             f"<span style='color:{BAND_BAR['low']}'>■</span> < ${b94:,.2f} (94%): {100 - high - mid:.0f}%<br>"
                             f"{n} trading days"))
    ticks = dict(ticks="outside", ticklen=6, showline=True, linecolor="#999")
    fig.update_layout(
        template="plotly_white", height=460, hovermode="closest",
        title=dict(text=f"<b>{ticker}: Cumulative Distribution of Adj Close, Trailing Year</b>"),
        margin=dict(l=60, r=40, t=70, b=55), meta={"norange": True},
        xaxis=dict(title="Adj Close ($)", tickprefix="$", tickformat=",.2f", range=[lo, hi], **ticks,
                   minor=dict(ticks="outside", ticklen=3, showgrid=False)),
        yaxis=dict(title="% of days at or below", ticksuffix="%", range=[0, 102], dtick=20, **ticks,
                   minor=dict(ticks="outside", ticklen=3, dtick=10, showgrid=False)),
    )
    return fig
