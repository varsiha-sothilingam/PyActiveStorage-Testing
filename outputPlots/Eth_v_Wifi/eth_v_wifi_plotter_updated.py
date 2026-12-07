import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.lines import Line2D
from scipy import stats
from pathlib import Path
import importlib.util

# --- GLOBAL CONFIGURATION ---
plt.rcParams['font.family'] = 'Arial'

# --- HELPER FUNCTIONS ---

def getVals(path, array_name="real_times"):
    file_path = Path(path)
    if not file_path.exists():
        return np.array([])
    spec = importlib.util.spec_from_file_location("module_from_file", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, array_name)

def plot_network_row(ax, y_pos, data_eth, data_wifi):
    """Plots Ethernet vs WiFi distributions."""
    colors = ["#159431", "#939393"] # Blue for Eth, Orange for WiFi


    datasets = [data_eth, data_wifi]
    
    for i, data in enumerate(datasets):
        if len(data) == 0: continue
        color = colors[i]
        #offset = 0.1 if i == 0 else 0.5
        offset = 0.1
        mean, std = np.mean(data), np.std(data)
        kde = stats.gaussian_kde(data)
        x_range = np.linspace(min(data) - std, max(data) + std, 100)
        kde_values = (kde(x_range) / max(kde(x_range))) * 0.35 
        
        ax.fill_between(x_range, y_pos + offset, y_pos + offset + kde_values, alpha=0.2, color=color)
        ax.plot(x_range, y_pos + offset + kde_values, color=color, lw=1)
        ax.errorbar(mean, y_pos + offset, xerr=std, fmt='o', color=color, 
                    elinewidth=2.5, capsize=4, markersize=8, zorder=3)

def set_padded_log_xlim(ax, *datasets, lower_bound=None, upper_bound=None):
    datasets = [data for data in datasets if len(data)]
    if not datasets:
        return
    if any(np.any(data <= 0) for data in datasets):
        raise ValueError("Logarithmic x-axis requires positive execution times.")

    lower = min(np.min(data) - np.std(data) for data in datasets)
    upper = max(np.max(data) + np.std(data) for data in datasets)
    if lower <= 0:
        lower = min(np.min(data) for data in datasets)
    if upper <= 0:
        raise ValueError("Logarithmic x-axis requires positive execution times.")

    lower = lower_bound if lower_bound is not None else lower / 1.05
    upper = upper_bound if upper_bound is not None else upper * 1.05
    if lower >= upper:
        raise ValueError("Logarithmic x-axis bounds must be increasing.")
    ax.set_xlim(lower, upper)

# --- PRIMARY PLOTTING FUNCTION ---

def generate_network_comparison_plot(custom_data, meta_text, save_path):
    fig = plt.figure(figsize=(12, 8))
    grid = fig.add_gridspec(2, 2, height_ratios=[1, 1], width_ratios=[1, 1])
    eth_left = fig.add_subplot(grid[0, 0])
    eth_right = fig.add_subplot(grid[0, 1], sharey=eth_left)
    wifi_left = fig.add_subplot(grid[1, 0])
    wifi_right = fig.add_subplot(grid[1, 1], sharey=wifi_left)

    (eth_active, eth_local, eth_label), (wifi_active, wifi_local, wifi_label) = custom_data
    plot_network_row(eth_left, 0, eth_active, eth_local)
    plot_network_row(eth_right, 0, eth_active, eth_local)
    plot_network_row(wifi_left, 0, wifi_active, wifi_local)
    plot_network_row(wifi_right, 0, wifi_active, wifi_local)

    for ax in (eth_left, eth_right, wifi_left, wifi_right):
        ax.set_xscale('log')
        ax.xaxis.set_major_locator(ticker.LogLocator(base=10, subs=np.arange(1, 10)))
        ax.xaxis.set_major_formatter(ticker.LogFormatter(base=10, labelOnlyBase=False))

    set_padded_log_xlim(eth_left, eth_active, eth_local, upper_bound=7)
    set_padded_log_xlim(eth_right, eth_active, eth_local, lower_bound=34)
    set_padded_log_xlim(wifi_left, wifi_active)
    set_padded_log_xlim(wifi_right, wifi_local)

    for left, right in ((eth_left, eth_right), (wifi_left, wifi_right)):
        left.set_ylim(0, 0.7)
        left.spines['right'].set_visible(False)
        right.spines['left'].set_visible(False)
        left.yaxis.tick_left()
        right.tick_params(left=False, labelleft=False)

    eth_left.set_yticks([0.3])
    eth_left.set_yticklabels([eth_label], fontsize=14)

    wifi_left.set_yticks([0.3])
    wifi_left.set_yticklabels([wifi_label], fontsize=14)

    d = 0.015
    for left, right in ((eth_left, eth_right), (wifi_left, wifi_right)):
        kwargs = dict(transform=left.transAxes, color='k', clip_on=False, lw=1)
        left.plot((1-d, 1+d), (-d, +d), **kwargs)
        left.plot((1-d, 1+d), (1-d, 1+d), **kwargs)
        kwargs.update(transform=right.transAxes)
        right.plot((-d/2, +d/2), (-d, +d), **kwargs)
        right.plot((-d/2, +d/2), (1-d, 1+d), **kwargs)

    fig.text(0.5, 0.02, 'Execution Time (seconds)', ha='center', fontsize=14)
    
    fig.text(0.1, 0.95, "Network Speed Impact on Data Reduction",
             fontweight='bold', fontsize=14, va='top')
    fig.text(0.1, 0.925, meta_text, fontsize=14, va='top')

    legend_el = [Line2D([0], [0], color="#159431", marker='o', lw=2, label='Active'),
                 Line2D([0], [0], color='#939393', marker='o', lw=2, label='Local')]
    #eth_right.legend(handles=legend_el, loc='upper right', frameon=False)
    eth_right.legend(
        handles=legend_el, loc='upper right', frameon=False,
        fontsize=14, markerscale=1.5, handlelength=2.0,
         title = "Average time", title_fontsize=14
    )
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    plt.savefig(save_path)

# --- MAIN EXECUTION ---

def main():
   
    f_wifi_local  = "../../output/UoREduroam/test_s3_Target75-Local-UoR_f_ch330a.pc19790301-def.nc_var_UM_m01s16i202_vn1106_slice_0_36_0_1753_0_2337_20260420_122343.py"
    f_wifi_active = "../../output/UoREduroam/test_s3_Target75-Active-UoR_f_ch330a.pc19790301-def.nc_var_UM_m01s16i202_vn1106_slice_0_36_0_1753_0_2337_20260420_105233.py"
    f_eth_local   = "../../output/Local_v_Active/f_ch330a.pc19790301-def_64Chunk/Target75_Local_f_ch330a.pc19790301-def.nc_var_UM_m01s16i202_vn1106_slice_0_36_0_1753_0_2337_20260407_144115.py"
    f_eth_active  = "../../output/Local_v_Active/f_ch330a.pc19790301-def_64Chunk/Target75_Active_f_ch330a.pc19790301-def.nc_var_UM_m01s16i202_vn1106_slice_0_36_0_1753_0_2337_20260407_142850.py"

    custom_data = [
        (
            getVals(f"{f_eth_active}"), 
            getVals(f"{f_eth_local}"), 
            "FAST"
        ),
        (
            getVals(f"{f_wifi_active}"), 
            getVals(f"{f_wifi_local}"), 
            "SLOW"
        )
    ]

    meta_label = (
        "File: ch330a.pc19790301-def.nc\n"
        "Variable: UM_m01s16i202_vn1106\n"
        "64 Chunks, 17.81 GB"
    )

    generate_network_comparison_plot(custom_data, meta_label, "Network_Active_Comparison_updated.pdf")

if __name__ == "__main__":
    main()
