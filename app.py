"""SUT gain calculator for moving coil cartridges.

Ideal step-up transformer model, same maths as the Excel `calc` sheet:
    overall gain   = n * RL / (Rc * n^2 + RL)
    output (mV)    = cartridge mV * overall gain
    reflected load = RL / n^2
    load ratio     = reflected load / Rc

Run locally:  streamlit run app.py
"""

import math

import pandas as pd
import streamlit as st

MODES = ["Turns X", "Gain X", "Gain dB"]

EXAMPLES = pd.DataFrame(
    [
        {"Name": "1:10 step-up", "Cart. mV": 0.4, "Cart. R (Ω)": 12.0, "Load R (Ω)": 47000.0, "Set by": "Turns X", "Value": 10.0},
        {"Name": "1:36 step-up", "Cart. mV": 0.4, "Cart. R (Ω)": 12.0, "Load R (Ω)": 47000.0, "Set by": "Turns X", "Value": 36.0},
    ]
)

# Colours (background, text) per band.
GREEN = ("#dff3e6", "#14683a")
YELLOW = ("#fbefc2", "#6e5200")
RED = ("#f9d9d6", "#a3261c")
GREY = ("#eef1f4", "#5b6776")


def out_band(mv):
    """Output voltage: <3 grey, 3-5 green, 5-8 yellow, >8 red."""
    if mv < 3:
        return GREY, "low"
    if mv <= 5:
        return GREEN, "in range"
    if mv <= 8:
        return YELLOW, "high"
    return RED, "too high"


def ratio_band(r):
    """Load ratio: <5 red (low), 5-10 yellow (moderate), >10 green (good)."""
    if r < 5:
        return RED, "low"
    if r <= 10:
        return YELLOW, "moderate"
    return GREEN, "good"


def calc(mv, rc, rl, mode, value):
    """Return (result dict, error string). Exactly one of them is None."""
    if not (mv > 0 and rl > 0 and value > 0 and rc >= 0):
        return None, "enter positive values"

    if mode == "Turns X":
        n = value
    else:
        gain = 10 ** (value / 20) if mode == "Gain dB" else value
        if rc == 0:
            n = gain
        else:
            disc = rl * rl - 4 * rc * gain * gain * rl
            if disc < 0:
                gmax = math.sqrt(rl / (4 * rc))
                return None, (
                    f"overall gain not reachable with {rc:g} Ω and {rl:g} Ω. "
                    f"Maximum is {gmax:.2f}× ({20 * math.log10(gmax):.1f} dB)."
                )
            # Lower root: the one that loads the cartridge least.
            n = (rl - math.sqrt(disc)) / (2 * rc * gain)

    gain = n * rl / (rc * n * n + rl)
    refl = rl / (n * n)
    return {
        "n": n,
        "gain_x": gain,
        "gain_db": 20 * math.log10(gain),
        "out_mv": mv * gain,
        "refl": refl,
        "ratio": refl / rc if rc > 0 else math.inf,
    }, None


def build_results(df):
    rows, errors = [], []
    for i, r in df.iterrows():
        try:
            args = (float(r["Cart. mV"]), float(r["Cart. R (Ω)"]), float(r["Load R (Ω)"]), r["Set by"], float(r["Value"]))
        except (TypeError, ValueError):
            args = (0, 0, 0, "Turns X", 0)
        res, err = calc(*args)
        name = r["Name"] or f"Row {i + 1}"
        if err:
            errors.append(f"{name}: {err}")
            rows.append({"Name": name, "Turns X": None, "Gain X": None, "Gain dB": None,
                         "Output (mV)": None, "Output status": "no result",
                         "Refl. load (Ω)": None, "Load ratio": None, "Ratio status": "no result"})
            continue
        rows.append({
            "Name": name,
            "Turns X": res["n"],
            "Gain X": res["gain_x"],
            "Gain dB": res["gain_db"],
            "Output (mV)": res["out_mv"],
            "Output status": out_band(res["out_mv"])[1],
            "Refl. load (Ω)": res["refl"],
            "Load ratio": res["ratio"],
            "Ratio status": ratio_band(res["ratio"])[1],
        })
    return pd.DataFrame(rows), errors


def style_results(res):
    def paint(value, band_fn):
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return f"background-color:{GREY[0]};color:{GREY[1]}"
        (bg, fg), _ = band_fn(value)
        return f"background-color:{bg};color:{fg};font-weight:600"

    return (
        res.style
        .map(lambda v: paint(v, out_band), subset=["Output (mV)"])
        .map(lambda v: paint(v, ratio_band), subset=["Load ratio"])
        .format({"Turns X": "{:.2f}", "Gain X": "{:.2f}", "Gain dB": "{:.2f}",
                 "Output (mV)": "{:.2f}", "Refl. load (Ω)": "{:,.1f}", "Load ratio": "{:.2f}"},
                na_rep="–")
    )


def legend():
    def chip(text, band):
        return (f"<span style='background:{band[0]};color:{band[1]};padding:3px 8px;"
                f"border-radius:4px;font-family:monospace;font-size:0.85em;margin-right:6px'>{text}</span>")

    st.markdown(
        "**Output voltage** "
        + chip("below 3 mV", GREY) + chip("3 to 5 mV", GREEN) + chip("5 to 8 mV", YELLOW) + chip("above 8 mV", RED)
        + "&nbsp;&nbsp;&nbsp;**Load ratio** "
        + chip("below 5 low", RED) + chip("5 to 10 moderate", YELLOW) + chip("above 10 good", GREEN),
        unsafe_allow_html=True,
    )


def main():
    st.set_page_config(page_title="SUT Gain Calculator", layout="wide")
    st.title("SUT gain calculator")
    st.caption("Step-up transformer for a moving coil cartridge. Set the turns ratio, "
               "or the overall gain you want, and read output voltage and load ratio.")
    legend()

    if "inputs" not in st.session_state:
        st.session_state["inputs"] = EXAMPLES.copy()

    if st.button("Reset to examples"):
        st.session_state["inputs"] = EXAMPLES.copy()
        st.session_state.pop("editor", None)
        st.rerun()

    st.subheader("Inputs")
    edited = st.data_editor(
        st.session_state["inputs"],
        key="editor",
        num_rows="dynamic",
        width="stretch",
        column_config={
            "Name": st.column_config.TextColumn("Name"),
            "Cart. mV": st.column_config.NumberColumn("Cart. output (mV)", min_value=0.0, format="%.3f"),
            "Cart. R (Ω)": st.column_config.NumberColumn("Cart. R (Ω)", min_value=0.0, format="%.2f"),
            "Load R (Ω)": st.column_config.NumberColumn("Secondary load (Ω)", min_value=0.0, format="%.0f"),
            "Set by": st.column_config.SelectboxColumn("Set by", options=MODES, required=True, default="Turns X"),
            "Value": st.column_config.NumberColumn("Value", min_value=0.0, format="%.3f"),
        },
    )

    edited = edited.fillna({"Name": "", "Set by": "Turns X"}).reset_index(drop=True)
    results, errors = build_results(edited)

    st.subheader("Results")
    st.dataframe(style_results(results), width="stretch", hide_index=True)
    for e in errors:
        st.error(e)

    with st.expander("How it is calculated"):
        st.markdown(
            """
- Overall gain = `n × RL / (Rc·n² + RL)`, output = cartridge mV × overall gain
- Reflected load = `RL / n²`, load ratio = reflected load / Rc
- Setting gain solves the equation for `n` and uses the lower solution (least load on the cartridge).
  Gain has a ceiling of `√(RL / 4Rc)`.
- Ideal transformer: no winding resistance, leakage inductance, cartridge inductance or cable
  capacitance. Treat it as a midband calculation, it does mot guarenteed flat frequency response, for best response use SUT tap closest to cartridge internal resistence.
"""
        )


if __name__ == "__main__":
    main()
