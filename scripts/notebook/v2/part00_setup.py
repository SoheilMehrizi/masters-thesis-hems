# Title, reading guide, and the setup cells (data, statistics helpers, figure style). Exec'd by build_v2.py.
md(r'''
# Causal, Twin-assisted LLM home energy management: results by research question (v2)

**Thesis results notebook, version 2.** It reports every experiment of the thesis: the development campaign, the
pre-registered held-out confirmatory test and the follow-up studies. Version 1 (`HEMS_Final_Results.ipynb`) is kept
unchanged. This version reads the same result files and reruns no simulation. It differs in three ways:

1. **It is organised by research question.** Each hypothesis has one chapter that holds all its evidence: the
   held-out test first, then the development evidence that explains it. Ablations, comparisons with other
   approaches, robustness, safety and cost, and the LLM studies follow as their own chapters.
2. **Every experiment uses the same card layout:** *Question → Why it matters → Setup → How to read the figure →
   figure → Key result → Interpretation → Caveats.* Each section can be read on its own.
3. **Every figure uses one visual language:** our approach is always in the same strong colour, comparators are
   grouped by role, and every contrast is drawn as the *advantage of our approach* (to the right = better for us).
''')

md(r'''
## How to read this notebook

**Colour key (used in every figure).**

| Colour | Role | Methods |
|---|---|---|
| <span style="color:#D55E00">■</span> vermillion | **Our approach** | Full workflow (causal diagnosis + synchronised Twin + LLM decisions + safety gate) |
| <span style="color:#F2A772">■</span> light vermillion | Variants of our approach | + robust when uncertain, + causal candidates, + active probing, + look-ahead / conditional plans |
| <span style="color:#009E73">■</span> green | Our workflow with a component removed | Diagnosis-free, optimizer only, no Twin ranking, ablation arms |
| <span style="color:#0072B2">■</span> blue | Alternative diagnosers | Rule, Bayesian, DBN, EECL, Agentic FDD diagnosis; adaptive model (no causal model) |
| <span style="color:#8C8C8C">■</span> grey | Conventional and literature controllers | Rule-based HEMS, El Makroum et al. (adapted), LA-UPAHEM (adapted) |

**Contrast plots (forest plots).** Each row is a paired difference between our approach and one comparator on the
same episodes. The dot is the mean, the bar its 95% bootstrap interval. A **filled dot** means the interval excludes
zero; a **hollow dot** means it does not. The **shaded half** of the plot is the side that favours the comparator.
The numbers on the right repeat the estimate, the interval and, where a test was pre-registered, its p-value.

**Glossary.**
* **Verified recovery** (primary endpoint): the share of *recoverable* fault episodes in which the home's service
  contract (comfort band, EV deadline, device limits) is met again, and stays met, by the cutoff. *Recoverable*
  means an evaluator-only **oracle witness**, which knows the true fault, can reach the contract from the same state.
* **Handover cohort** (primary): every method takes over the same certified plant state 3 h after the fault starts.
  **Onset cohort** (co-primary): the method controls the home from the moment the fault starts.
* **Clean** condition: exact sensors and models. **Realistic** condition (confirmatory): low sensor noise + device
  Twin mismatch + a calibrated plant–Twin thermal bias.
* **Development** data: the 8 development windows (and 10 development houses) used to build and tune the method.
  **Held-out** data: 8 test windows and 3 test houses, locked until the protocol was frozen and run once.
* **Comfort violation** in °C·h: degrees outside the comfort band, summed over hours. Lower is better.
* **Cost**: terminal-adjusted energy cost per 72-h episode (stored energy credited at the end). Lower is better.
''')

code(r'''
import json, os, re, sys, warnings
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.transforms as mtransforms
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.lines import Line2D
from IPython.display import display, Markdown
warnings.filterwarnings('ignore', category=FutureWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)
warnings.filterwarnings('ignore', category=RuntimeWarning)

ROOT = Path.cwd()
while not (ROOT / 'pyproject.toml').exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / 'src'))
from hems_sim.evaluation.diagnostic_metrics import expected_calibration_error

DATA = Path(os.environ.get('HEMS_RESULTS_DIR', ROOT / 'reports/experiments'))  # override only for testing
FIGURES = DATA / 'figures_v2'
FIGURES.mkdir(parents=True, exist_ok=True)
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
pd.set_option('display.precision', 3)
pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 40)
pd.set_option('display.max_rows', 120)


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))
''')

md(r'''
### Figure style and method roles

One palette for the whole notebook (Okabe–Ito colours, distinguishable with the common colour-vision deficiencies).
Methods are coloured by their **role** in the comparison, not individually, so a reader can find our approach and
the type of each competitor at a glance.
''')

code(r'''
# ---- palette: one colour per role (Okabe-Ito), never cycled ----------------------------------------------------
OURS, VARIANT, ABLATED, DIAGNOSER, CONVENTIONAL, ORACLE = '#D55E00', '#F2A772', '#009E73', '#0072B2', '#8C8C8C', '#BDBDBD'
INK, MUTED, GRID, SHADE = '#1A1A1A', '#6B6B6B', '#E9E9E9', '#F3F3F3'
SUPPORTED, NOT_SUPPORTED = '#009E73', '#8C8C8C'
SEQUENTIAL = LinearSegmentedColormap.from_list('seq', ['#FFFFFF', '#CFE3F3', '#7FB2DA', '#2F78B7', '#0B3E73'])
RECOVERY_CMAP = LinearSegmentedColormap.from_list('recovery', ['#7A3A00', '#D55E00', '#F5C9A4', '#F7F7F7', '#9CCBE6', '#2F78B7', '#0B3E73'])
DIVERGING = LinearSegmentedColormap.from_list('div', ['#0B3E73', '#7FB2DA', '#F7F7F7', '#F2A772', '#A33F00'])

plt.rcParams.update({
    'figure.dpi': 110, 'savefig.dpi': 200, 'font.size': 9.5, 'font.family': 'DejaVu Sans',
    'axes.titlesize': 10.5, 'axes.titleweight': 'bold', 'axes.titlelocation': 'left', 'axes.titlepad': 18,
    'axes.labelsize': 9.5, 'axes.labelcolor': INK, 'axes.edgecolor': '#BDBDBD', 'axes.linewidth': .8,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'axes.axisbelow': True,
    'grid.color': GRID, 'grid.linewidth': .8, 'xtick.color': MUTED, 'ytick.color': INK,
    'xtick.labelsize': 8.5, 'ytick.labelsize': 8.5, 'legend.frameon': False, 'legend.fontsize': 8.5,
    'figure.facecolor': 'white', 'pdf.fonttype': 42})

METHOD_LABEL = {
    'full': 'Full workflow (ours)', 'full_active': 'Ours + active probing', 'full_causal': 'Ours + causal candidates',
    'full_robust': 'Ours + robust when uncertain', 'full_lookahead': 'Ours + 3-h look-ahead',
    'full_conditional': 'Ours + conditional 3-step plans', 'no_twin_ranking': 'No Twin ranking',
    'diagnosis_free': 'Diagnosis-free', 'optimizer_only': 'Optimizer only',
    'rule_diagnosis': 'Rule diagnosis', 'bayesian_diagnosis': 'Bayesian diagnosis',
    'dbn_diagnosis': 'DBN diagnosis [ref. paper]', 'eecl_diagnosis': 'EECL diagnosis [ref. paper]',
    'agentic_fdd_diagnosis': 'Agentic FDD [ref. paper]', 'adaptive_model': 'Adaptive model (no SCM)',
    'rule_based': 'Rule-based HEMS', 'el_makroum': 'El Makroum et al. (adapted)',
    'la_upahem': 'LA-UPAHEM (adapted)', 'oracle_witness': 'Oracle witness*'}
METHOD_ROLE = {'full': 'ours', 'full_active': 'variant', 'full_causal': 'variant', 'full_robust': 'variant',
               'full_lookahead': 'variant', 'full_conditional': 'variant', 'no_twin_ranking': 'ablated',
               'diagnosis_free': 'ablated', 'optimizer_only': 'ablated', 'rule_diagnosis': 'diagnoser',
               'bayesian_diagnosis': 'diagnoser', 'dbn_diagnosis': 'diagnoser', 'eecl_diagnosis': 'diagnoser',
               'agentic_fdd_diagnosis': 'diagnoser', 'adaptive_model': 'diagnoser', 'rule_based': 'conventional',
               'el_makroum': 'conventional', 'la_upahem': 'conventional', 'oracle_witness': 'oracle'}
ROLE_COLOR = {'ours': OURS, 'variant': VARIANT, 'ablated': ABLATED, 'diagnoser': DIAGNOSER,
              'conventional': CONVENTIONAL, 'oracle': ORACLE}
ROLE_LABEL = {'ours': 'Our approach', 'variant': 'Variants of our approach', 'ablated': 'Component removed',
              'diagnoser': 'Alternative diagnosers', 'conventional': 'Conventional / literature'}
METHOD_ORDER = ['full', 'full_robust', 'full_causal', 'full_active', 'no_twin_ranking', 'diagnosis_free',
                'optimizer_only', 'bayesian_diagnosis', 'rule_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
                'agentic_fdd_diagnosis', 'adaptive_model', 'rule_based']
DIAGNOSER_ORDER = ['full', 'bayesian_diagnosis', 'rule_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
                   'agentic_fdd_diagnosis']
DIAGNOSER_LABEL = {'full': 'Dynamic SCM (ours)', 'bayesian_diagnosis': 'Bayesian', 'rule_diagnosis': 'Rule-based',
                   'dbn_diagnosis': 'DBN [ref.]', 'eecl_diagnosis': 'EECL [ref.]', 'agentic_fdd_diagnosis': 'Agentic FDD [ref.]'}
DIAGNOSER_COLOR = {'full': OURS, 'bayesian_diagnosis': DIAGNOSER, 'rule_diagnosis': '#56B4E9',
                   'dbn_diagnosis': '#CC79A7', 'eecl_diagnosis': '#E69F00', 'agentic_fdd_diagnosis': '#7F7F7F'}
VARIANT_LABEL = {'no_abstention': 'no abstention/unknown', 'no_confounded': 'no confounded status',
                 'd2': '+ D2 diagnosis check', 'd2_no_abstention': '+ D2, no abstention',
                 'd2_no_confounded': '+ D2, no confounded', 'twin_unsynced': 'open-loop (unsynchronised) Twin',
                 'blocking_gate': 'blocking gate'}
FAMILY_ORDER = ['healthy', 'equipment, catalogue', 'simultaneous, catalogue', 'cascading, catalogue',
                'intermittent, catalogue', 'equipment, off-catalogue severity', 'equipment, outside catalogue',
                'sensor fault, outside catalogue', 'forecast error', 'preference drift', 'delivery failure']
CONDITION_LABEL = {'clean': 'clean', 'noise_low': 'low noise', 'noise_high': 'high noise',
                   'twin_mismatch': 'device Twin mismatch', 'thermal_mismatch_plant': 'plant–Twin thermal mismatch',
                   'realistic': 'realistic (confirmatory)'}
HIGHER_IS_BETTER = {'verified_recovery', 'restored', 'ev_deadline_met'}


def mlabel(m):
    return METHOD_LABEL.get(m, m)


def mcolor(m):
    return ROLE_COLOR[METHOD_ROLE.get(m, 'conventional')]


def label_methods(index):
    return [mlabel(m) for m in index]


FIG = {'chapter': 0, 'n': 0}


def chapter(n):
    FIG['chapter'], FIG['n'] = n, 0


def save(fig, slug):
    """Save as PNG (notebook, slides) and PDF (LaTeX); returns the figure number used in the caption."""
    FIG['n'] += 1
    number = f"{FIG['chapter']}.{FIG['n']}"
    ch = FIG['chapter']
    stem = f"fig{ch:02d}_{FIG['n']:02d}_{slug}" if isinstance(ch, int) else f"fig{ch}_{FIG['n']:02d}_{slug}"
    fig.savefig(FIGURES / f'{stem}.png', bbox_inches='tight', facecolor='white')
    fig.savefig(FIGURES / f'{stem}.pdf', bbox_inches='tight', facecolor='white')
    return number


def caption(number, text):
    display(Markdown(f'**Figure {number}.** {text}'))


def panel_labels(axes, start='a'):
    for i, ax in enumerate(np.ravel(axes)):
        ax.annotate(f'({chr(ord(start) + i)})', xy=(0, 1), xycoords='axes fraction', xytext=(-8, 18),
                    textcoords='offset points', fontsize=11, fontweight='bold', va='baseline', ha='right', color=INK)


def style_method_ticks(ax, methods, axis='y'):
    """Bold tick label for our approach; tick colour by role."""
    ticks = ax.get_yticklabels() if axis == 'y' else ax.get_xticklabels()
    for tick, m in zip(ticks, methods):
        if m == 'full':
            tick.set_fontweight('bold'); tick.set_color(OURS)


def role_legend(ax, roles, loc='lower right', **kw):
    handles = [Patch(color=ROLE_COLOR[r], label=ROLE_LABEL[r]) for r in roles]
    return ax.legend(handles=handles, loc=loc, **kw)


def note(fig, text, y=-0.01):
    fig.text(0.01, y, text, fontsize=7.8, color=MUTED, ha='left', va='top', wrap=True)
''')

code(r'''
# ---- data ------------------------------------------------------------------------------------------------------
frame = pd.read_csv(DATA / 'campaign_v3_runs.csv.gz', low_memory=False)
frame['variant'] = frame['variant'].fillna('')
frame['condition'] = frame['condition'].fillna('clean')
frame['building'] = frame['building'].fillna(REFERENCE)
frame['family'] = pd.Categorical(frame['family'], FAMILY_ORDER, ordered=True)
diag = pd.read_csv(DATA / 'campaign_v3_diagnosis.csv.gz', low_memory=False)
diag['variant'] = diag['variant'].fillna('')
extras = json.loads((DATA / 'campaign_v3_extras.json').read_text())
compared = frame[frame.method != 'oracle_witness']

held = pd.read_csv(DATA / 'heldout_v1_runs.csv.gz', low_memory=False)
held['building'] = held['building'].fillna(REFERENCE)
held['condition'] = held['condition'].fillna('clean')
held['variant'] = held['variant'].fillna('')
confirm = json.loads((DATA / 'heldout_v1_confirmatory.json').read_text())

COMPLETION_STUDIES = {s for s in frame.study.unique() if str(s).startswith('ablation_')}
print(f"Development campaign: {len(frame):,} assigned runs in {frame.study.nunique()} studies "
      f"(the {len(COMPLETION_STUDIES)} ablation_* studies were added by the ablation-completion campaign), "
      f"{int((frame.status != 'completed').sum())} not completed.")
print(f"Held-out campaign: {len(held):,} assigned runs, {int((held.status != 'completed').sum())} not completed.")
print(f"{len(diag):,} diagnosed post-onset hours (development).")
''')

code(r'''
# ---- statistics: paired differences and the window-cluster bootstrap (same estimator as v1 and the protocol) ---
def paired(data, reference, comparison, metric,
           keys=('condition', 'building', 'window', 'seed', 'scenario', 'onset_step', 'tariff')):
    keys = [k for k in keys if k in data.columns]
    a = data[data.method == reference].drop_duplicates(keys).set_index(keys)[metric]
    b = data[data.method == comparison].drop_duplicates(keys).set_index(keys)[metric]
    joined = pd.concat([a.rename('reference'), b.rename('comparison')], axis=1).dropna()
    joined['diff'] = joined['comparison'] - joined['reference']
    return joined.reset_index()


def cluster_bootstrap(diffs, reps=4000, seed=7, return_draws=False):
    """Mean difference with a 95% percentile interval. One house: resample windows. Several houses:
    two-stage (houses, then windows within each sampled house)."""
    if len(diffs) == 0:
        return (np.nan, np.nan, np.nan, np.array([])) if return_draws else (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    houses = {h: [g['diff'].to_numpy() for _, g in part.groupby('window')] for h, part in diffs.groupby('building')}
    keys = list(houses)
    draws = np.empty(reps)
    for r in range(reps):
        chosen = keys if len(keys) == 1 else [keys[i] for i in rng.integers(0, len(keys), len(keys))]
        values = []
        for h in chosen:
            groups = houses[h]
            values.extend(groups[i] for i in rng.integers(0, len(groups), len(groups)))
        draws[r] = np.concatenate(values).mean()
    low, high = np.percentile(draws, [2.5, 97.5])
    mean = float(diffs['diff'].mean())
    return (mean, float(low), float(high), draws) if return_draws else (mean, float(low), float(high))


def advantage(data, comparator, metric, reference='full', **kw):
    """Advantage of `reference` (our approach) over `comparator`, oriented so that POSITIVE = better for ours:
    recovery: ours − comparator; comfort, cost, shortfall: comparator − ours."""
    d = paired(data, reference, comparator, metric, **kw)
    if not len(d):
        return None
    mean, low, high, draws = cluster_bootstrap(d, return_draws=True)
    sign = -1 if metric in HIGHER_IS_BETTER else 1
    est, lo, hi = sign * mean, *sorted((sign * low, sign * high))
    return dict(comparator=comparator, label=mlabel(comparator), metric=metric, estimate=est, ci_low=lo, ci_high=hi,
                pairs=len(d), windows=d['window'].nunique(), houses=d['building'].nunique(),
                p_one_sided=float((sign * draws <= 0).mean()),
                ours_mean=d['reference'].mean(), comparator_mean=d['comparison'].mean())


def advantages(data, comparators, metrics, reference='full', recoverable_only_for_recovery=True):
    rows = []
    for metric in metrics:
        sub = data[data.cohort == 'reactive, recoverable'] if (metric in HIGHER_IS_BETTER and recoverable_only_for_recovery) else data
        for c in comparators:
            r = advantage(sub, c, metric, reference)
            if r:
                rows.append(r)
    return pd.DataFrame(rows)


def per_method(data, metric, methods):
    rows = []
    for method in methods:
        sub = data[data.method == method].dropna(subset=[metric]).assign(diff=lambda t: t[metric])
        if not len(sub):
            continue
        mean, low, high = cluster_bootstrap(sub)
        rows.append(dict(method=method, label=mlabel(method), value=mean, ci_low=low, ci_high=high, n=len(sub)))
    return pd.DataFrame(rows)


def holm(pvalues):
    order = np.argsort(pvalues)
    adjusted, running = np.empty(len(pvalues)), 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted
''')

code(r'''
# ---- plotting helpers -------------------------------------------------------------------------------------------
def forest(ax, rows, *, label='label', est='estimate', lo='ci_low', hi='ci_high', color=None, colors=None,
           left_text='favours comparator', right_text='favours our approach', annotate=True, p=None, p_name='p',
           fmt='{:+.3f}', xlabel=None, dev=None, margin=None, shade=True, fontsize=8.2, ann_x=1.02):
    """Forest plot of 'advantage of our approach' rows. Filled marker = 95% CI excludes 0; hollow = it does not.
    `dev`: optional column of development estimates drawn as small diamonds. `margin`: non-inferiority margin."""
    rows = rows.reset_index(drop=True)
    y = np.arange(len(rows))[::-1]
    for yi, (_, r) in zip(y, rows.iterrows()):
        c = (colors[r.name] if isinstance(colors, (list, tuple)) else colors.get(r[label], OURS)) if colors is not None else (color or OURS)
        significant = (r[lo] > 1e-12) or (r[hi] < -1e-12)
        ax.hlines(yi, r[lo], r[hi], color=c, linewidth=2.4, zorder=3)
        ax.plot(r[est], yi, 'o', markersize=7.5, zorder=4, markeredgewidth=1.8, markeredgecolor=c,
                markerfacecolor=c if significant else 'white')
        if dev is not None and pd.notna(r.get(dev)):
            ax.plot(r[dev], yi, 'D', color=INK, markersize=4.2, zorder=5, alpha=.75)
        if annotate:
            f0 = lambda v: fmt.format(round(float(v), 6) + 0.0)
            txt = f"{f0(r[est])}  [{f0(r[lo])}, {f0(r[hi])}]"
            if p is not None and pd.notna(r.get(p)):
                pv = r[p]
                txt += f"   {p_name} {'< 0.001' if pv < 0.001 else f'= {pv:.3f}'}"
            ax.text(ann_x, yi, txt, transform=ax.get_yaxis_transform(), va='center', fontsize=7.8, color=INK,
                    family='DejaVu Sans Mono')
    ax.set_yticks(y, rows[label], fontsize=fontsize)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.axvline(0, color='#7A7A7A', linewidth=1, zorder=2)
    if margin is not None:
        ax.axvline(margin, color=MUTED, linewidth=1, linestyle=':', zorder=2)
    ax.grid(axis='y', visible=False)
    xmin, xmax = ax.get_xlim()
    span = max(abs(xmin), abs(xmax), 1e-9)
    xmin, xmax = min(xmin, -0.25 * span), max(xmax, 0.25 * span)
    ax.set_xlim(xmin, xmax)
    if shade:
        ax.axvspan(xmin, 0, color=SHADE, zorder=0)
    trans = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
    ax.text(0, 1.005, f'← {left_text}  ', transform=trans, ha='right', va='bottom', fontsize=7.6, color=MUTED)
    ax.text(0, 1.005, f'  {right_text} →', transform=trans, ha='left', va='bottom', fontsize=7.6, color=OURS)
    if xlabel:
        ax.set_xlabel(xlabel)
    return y


def method_dots(ax, table, *, value='value', lo='ci_low', hi='ci_high', xlabel=None, fmt='{:.2f}', xlim=None,
                show_n=True, value_x=1.01):
    """One row per method, coloured by role, our approach in bold, value printed at the right."""
    table = table.reset_index(drop=True)
    y = np.arange(len(table))[::-1]
    for yi, (_, r) in zip(y, table.iterrows()):
        c = mcolor(r['method'])
        lw = 3 if r['method'] == 'full' else 2
        if lo in table and pd.notna(r[lo]):
            ax.hlines(yi, r[lo], r[hi], color=c, linewidth=lw, zorder=3)
        ax.plot(r[value], yi, 'o', color=c, markersize=9 if r['method'] == 'full' else 7, zorder=4,
                markeredgecolor='white', markeredgewidth=1.2)
        txt = fmt.format(r[value]) + (f"  (n={int(r['n'])})" if show_n and 'n' in table and pd.notna(r.get('n')) else '')
        ax.text(value_x, yi, txt, transform=ax.get_yaxis_transform(), va='center', fontsize=7.8,
                color=OURS if r['method'] == 'full' else INK, fontweight='bold' if r['method'] == 'full' else 'normal')
    ax.set_yticks(y, [mlabel(m) for m in table['method']])
    style_method_ticks(ax, list(table['method']))
    if 'full' in set(table['method']):
        yo = y[list(table['method']).index('full')]
        ax.axhspan(yo - .45, yo + .45, color='#FBE3D3', zorder=0)
    ax.grid(axis='y', visible=False)
    if xlim:
        ax.set_xlim(*xlim)
    if xlabel:
        ax.set_xlabel(xlabel)
    return y


def heat(ax, matrix, *, cmap=SEQUENTIAL, vmin=None, vmax=None, norm=None, fmt='{:.2f}', fontsize=7.2,
         text_threshold=None, xlabels=None, ylabels=None, rotate=35):
    values = matrix.to_numpy(dtype=float)
    image = ax.imshow(values, cmap=cmap, aspect='auto', vmin=None if norm else vmin, vmax=None if norm else vmax, norm=norm)
    rgba = image.cmap(image.norm(np.nan_to_num(values, nan=0)))
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            v = values[i, j]
            if np.isnan(v):
                ax.text(j, i, '–', ha='center', va='center', fontsize=fontsize, color='#B0B0B0')
                continue
            lum = 0.299 * rgba[i, j, 0] + 0.587 * rgba[i, j, 1] + 0.114 * rgba[i, j, 2]
            ax.text(j, i, fmt.format(v), ha='center', va='center', fontsize=fontsize, color='white' if lum < .5 else INK)
    ax.set_xticks(range(values.shape[1]), xlabels if xlabels is not None else matrix.columns, rotation=rotate,
                  ha='right' if rotate else 'center')
    ax.set_yticks(range(values.shape[0]), ylabels if ylabels is not None else matrix.index)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-.5, values.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-.5, values.shape[0], 1), minor=True)
    ax.grid(which='minor', color='white', linewidth=1.2)
    ax.tick_params(which='minor', length=0)
    return image
''')
