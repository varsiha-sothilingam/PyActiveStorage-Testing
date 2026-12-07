import importlib.util
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.lines import Line2D
import numpy as np
from scipy import stats

# --- GLOBAL CONFIGURATION ---
plt.rcParams['font.family'] = 'Arial'
ROW_SPACING = 0.8
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
SHOW_DISTRIBUTIONS = True
SHOW_MEAN_VALUES = False

# --- HELPER FUNCTIONS ---

def getVals(path, array_name="real_times"):
    """Load a Python file at 'path' as a module and return the specified array."""
    file_path = Path(path)
    if not file_path.exists():
        print(f"DEBUG: File not found at {file_path}")
        return np.array([])
    spec = importlib.util.spec_from_file_location("module_from_file", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, array_name, np.array([]))


def calculate_stats(data_on, data_off):
    """Returns a dictionary of statistics for Active (on) and Local (off) data."""
    if len(data_on) == 0 or len(data_off) == 0:
        return None

    m_on, s_on = np.mean(data_on), np.std(data_on)
    m_off, s_off = np.mean(data_off), np.std(data_off)
    ratio = m_off / m_on
    ratio_std = ratio * np.sqrt((s_off / m_off)**2 + (s_on / m_on)**2)

    return {
        "mean_on": m_on, "std_on": s_on,
        "mean_off": m_off, "std_off": s_off,
        "ratio": ratio, "ratio_std": ratio_std
    }


def plot_dual_hybrid_row(ax, y_pos, data_on, data_off, show_violins=True):
    """Plots the violin and error bars for a single row."""
    colors = ["#028F00", "#939393"]
    for i, data in enumerate([data_on, data_off]):
        if len(data) == 0:
            continue
        
        color = colors[i]
        offset = 0.3# if i == 0 else 0.5
        mean, std = np.mean(data), np.std(data)

        if show_violins:
            kde = stats.gaussian_kde(data)
            x_range = np.linspace(min(data) - std, max(data) + std, 100)
            kde_values = (kde(x_range) / max(kde(x_range))) * 0.35
            ax.fill_between(x_range, y_pos + offset, y_pos + offset + kde_values, alpha=0.2, color=color)
            ax.plot(x_range, y_pos + offset + kde_values, color=color, lw=1)

        ax.errorbar(mean, y_pos + offset, xerr=std, fmt='o', color=color,
                    elinewidth=2.5, capsize=4, markersize=8, zorder=3)


# --- PRIMARY PLOTTING FUNCTION ---

def generate_execution_plot(custom_data, meta_text, save_path, xscale='linear', xlim=None, x_locator=None):
    """Unified execution plot generator handling both linear and log scales."""
    fig, ax = plt.subplots(figsize=(12, 8))
    y_ticks, y_labels = [], []
    summary_stats = {"on_means": [], "on_stds": [], "off_means": [], "off_stds": []}

    for i, (d_on, d_off, label) in enumerate(custom_data):
        if len(d_on) == 0:
            continue

        y_pos = i * ROW_SPACING
        plot_dual_hybrid_row(
            ax, y_pos, d_on, d_off, show_violins=SHOW_DISTRIBUTIONS
        )

        y_ticks.append(y_pos + 0.3)
        y_labels.append(label)

        if SHOW_MEAN_VALUES:
            labels_text = []
            values_text = []
            for name, data in (("Active", d_on), ("Local", d_off)):
                if len(data):
                    labels_text.append(f"{name}:")
                    values_text.append(
                        f"{np.mean(data):>7.2f} ± {np.std(data):>5.2f}"
                    )

            ax.text(0.835, y_pos + 0.3, "\n".join(labels_text),
                    transform=ax.get_yaxis_transform(), fontsize=14,
                    va='center', ha='right')
            ax.text(0.84, y_pos + 0.3, "\n".join(values_text),
                    transform=ax.get_yaxis_transform(), fontsize=14,
                    va='center', ha='left', family='monospace')

        if i < len(custom_data) - 1:
            ax.axhline(y_pos + 0.6 + ROW_SPACING / 2, color="#bbbbbb", lw=1.5, linestyle=':')

        s = calculate_stats(d_on, d_off)
        if s:
            summary_stats["on_means"].append(s['mean_on'])
            summary_stats["on_stds"].append(s['std_on'])
            summary_stats["off_means"].append(s['mean_off'])
            summary_stats["off_stds"].append(s['std_off'])

    # Scale and Limits
    ax.set_ylim(0.2, (len(custom_data) * ROW_SPACING) + 0.5)
    
    if xscale == 'symlog':
        ax.set_xscale('symlog', linthresh=35)
    if xlim:
        ax.set_xlim(*xlim)
    if x_locator:
        ax.xaxis.set_major_locator(ticker.FixedLocator(x_locator))

    ax.set_yticks(y_ticks)
    ax.set_yticklabels(y_labels, fontsize=14)
    ax.set_xlabel('Execution Time (seconds)', fontsize=14)
    ax.set_ylabel('Data Slice Size (%)', fontsize=14)

    # Header & Legend
    ax.text(0.01, 0.98, "Execution time relative to data slice size",
            fontweight='bold', transform=ax.transAxes, fontsize=14, va='top')
    ax.text(0.01, 0.945, meta_text, transform=ax.transAxes, fontsize=14, va='top', linespacing=1.5)

    legend_el = [
        Line2D([0], [0], color="#028F00", marker='o', lw=1.0, label='Active Storage'),
        Line2D([0], [0], color='#939393', marker='o', lw=1.0, label='Local Storage ')
    ]
    ax.legend(handles=legend_el, loc='upper right', frameon=False, fontsize=14,markerscale=1.5, handlelength=2.0, bbox_to_anchor=(0.95, 1.0), title = "Average time", title_fontsize=14)

    plt.tight_layout()
    plt.savefig(save_path)
    return summary_stats


# --- MAIN EXECUTION ---

def main():

    base_coarse = "/Users/dh935740@reading.ac.uk/testing_PyActiveStorage/tests_Varsiha/output/ScalingDataSize_https_Aug2026/"
    file_registry_coarse = [
       # ("Slice_1_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_12_0_19_0_144_0_192-20260820-095932_20260820_100126.py", "Slice_1_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_12_0_19_0_144_0_192-20260820-153313_20260820_153605.py", "1"),
       # ("Slice_5_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_60_0_19_0_144_0_192-20260820-100205_20260820_100434.py", "Slice_5_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_60_0_19_0_144_0_192-20260820-152512_20260820_152847.py", "5"),  
       # ("Slice_10_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_120_0_19_0_144_0_192-20260820-100725_20260820_100936.py", "Slice_10_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_120_0_19_0_144_0_192-20260820-151402_20260820_151802.py", "10"),
       # ("Slice_20_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_240_0_19_0_144_0_192-20260820-101008_20260820_101229.py", "Slice_20_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_240_0_19_0_144_0_192-20260820-150447_20260820_150945.py", "20"),
        ("Slice_25_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_300_0_19_0_144_0_192-20260820-101248_20260820_101503.py", "Slice_25_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_300_0_19_0_144_0_192-20260820-145854_20260820_150426.py", "25"),
        ("Slice_50_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_600_0_19_0_144_0_192-20260820-101802_20260820_102029.py", "Slice_50_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_600_0_19_0_144_0_192-20260820-144915_20260820_145739.py", "50"),
        ("Slice_75_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_900_0_19_0_144_0_192-20260820-102728_20260820_103221.py", "Slice_75_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_900_0_19_0_144_0_192-20260820-142507_20260820_143629.py", "75"), 
        ("Slice_100_Active_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_1200_0_19_0_144_0_192-20260820-103346_20260820_104006.py", "Slice_100_Local_https_f_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc_var_ta_slice_0_1200_0_19_0_144_0_192-20260820-104107_20260820_105547.py", "100") 
    ]

    custom_data_coarse = [(getVals(f"{base_coarse}{act}"), getVals(f"{base_coarse}{loc}"), lbl) for act, loc, lbl in file_registry_coarse]
    meta_label_coarse = (
        "File: ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912.nc\n"
        "Variable: ta\n"
        "1200 Chunks, 1.00 GB"
    )
    
    save_filename = f"ExecutionTime_HTTPS_Local_v_Active_ta_Amon_HadGEM3-GC31-LL_piControl_r1i1p1f1_gn_185001-194912-{TIMESTAMP}.pdf"
    
    stats_64 = generate_execution_plot(
        custom_data_coarse, 
        meta_label_coarse, 
        save_path=save_filename,
        xscale='linear',
        xlim=(0, 100)
    )





if __name__ == "__main__":
    main()