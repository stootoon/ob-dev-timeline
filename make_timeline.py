#!/usr/bin/env python3
"""Generate the olfactory bulb development timeline.

Writes, next to this script:
  ob-dev-timeline-strip.png   all events side by side
  ob-dev-timeline.pdf         one event per page, with title page and sources
  ob-dev-timeline.gif         the same frames as an animation
  ob-dev-timeline-4k.mp4      the same frames as a 4K video (needs ffmpeg; skip with --skip-video)

Needs matplotlib and Pillow. To change the timeline, edit EVENTS (one entry per frame:
age, title, detail, and the changes that frame makes to the drawing state), CITES and BIB.

Built by Claude Fable 5.2 on 14 Dec 2026, in conversation with Sina Tootoonian.
"""
import copy, os, pathlib, shutil, subprocess, sys, tempfile, textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Rectangle, FancyBboxPatch
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image

OUT = pathlib.Path(__file__).resolve().parent


def git_version():
    """Short hash of the commit this script is checked out at, for the title slide.
    A trailing "+" means the script has been edited since that commit."""
    try:
        g = ["git", "-C", str(OUT)]
        h = subprocess.run(g + ["rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(g + ["diff", "--quiet", "HEAD", "--", "make_timeline.py"]).returncode != 0
        return h + ("+" if dirty else "")
    except Exception:
        return "unversioned"

VERSION = git_version()

matplotlib.rcParams.update({'axes.labelsize': 10.0,
 'axes.linewidth': 0.6,
 'axes.spines.right': False,
 'axes.spines.top': False,
 'axes.titlelocation': 'left',
 'axes.titlesize': 10.0,
 'backend_fallback': False,
 'figure.dpi': 200.0,
 'legend.fontsize': 8.0,
 'legend.frameon': False,
 'patch.linewidth': 0.6,
 'pdf.fonttype': 42,
 'ps.fonttype': 42,
 'savefig.dpi': 400.0,
 'xtick.labelsize': 7.0,
 'xtick.major.size': 3.0,
 'xtick.major.width': 0.6,
 'ytick.labelsize': 7.0,
 'ytick.major.size': 3.0,
 'ytick.major.width': 0.6})
matplotlib.rcParams['savefig.bbox'] = 'standard'

# captions are wrapped two characters narrower than the widths passed in the drawing code
textwrap._ow = textwrap.wrap
textwrap.wrap = lambda t, w: textwrap._ow(t, w - 2)

# ---- colours and layout
RED = '#E0002B'
PUR = '#534AB7'
PURF = '#AFA9EC'
TEAL = '#0F6E56'
TEALF = '#5DCAA5'
GRY = '#5E5E5E'
GRYF = '#D1D1D1'
COR = '#3D4B5C'
CORF = '#DDE3EA'
AMB = '#BA7517'
AMBF = '#FAC775'
NA_C = '#185FA5'
HT_C = '#993556'
ACH_C = '#3B6D11'
INK = '#2C2C2C'
CHECK = '#2E8B2E'
GHOST = {'color': '#E0002B', 'lw': 1.0, 'ls': (0, (2, 2)), 'alpha': 0.55}
GX = [25, 60, 95]
GC_COLS = [35, 54, 72, 85, 108, 119]
GC_ROWS = [216, 226, 236, 246]
GC_ORDER = [(3, 0), (0, 0), (2, 0), (1, 0), (4, 0), (5, 0), (0, 1), (2, 1), (4, 1), (1, 1), (3, 1), (5, 1), (0, 2), (2, 2), (4, 2), (1, 2), (3, 2), (5, 2), (0, 3), (1, 3), (2, 3), (3, 3), (4, 3), (5, 3)]
RAIL = {0: (None, None), 1: (45, 75), 2: (60, 60), 3: (90, 40), 4: (122, 8)}
FBX = {0: [], 1: [8], 2: [6, 14], 3: [5, 11, 17], 4: [4, 10, 16, 22]}
FBY = [228, 236, 244, 252]
X_START = 62
PITCH = 150
U = 0.0118
FW = 690
FH = 388.125
FIGW = 11.8576
FIGH = 6.6699
FU = FIGW / FW
DPI4K = 3840 / FIGW

# ---- drawing state before the first event
BASE = {'ach': 0,
 'axons': False,
 'cb': [],
 'conn': [],
 'couple': 0,
 'cr': [],
 'ctx_cells': 2,
 'ctx_lam': False,
 'ctx_solid': False,
 'ctx_syn': 0,
 'ctx_ticks': 0,
 'early_dend': 0,
 'etc': False,
 'fb': 0,
 'gc': 0,
 'glom': 'none',
 'glom_syn': False,
 'ht': 0,
 'lot': 'none',
 'lot_done': False,
 'mitral': [],
 'myelin': 0.6,
 'na': 0,
 'new_gc': False,
 'osn': 0,
 'rail': 0,
 'syn_dot': False,
 'sync': False,
 'th': [],
 'tufted': 0,
 'vz_new': 0,
 'vz_sq': 7}
base = BASE

# ---- one entry per frame: (age, title, detail, changes to the drawing state)
EVENTS = [('E10.5–11', 'First mitral cells are born', 'Birth peaks E11–13.', {'mitral': [(45, 245, 'round', []), (85, 240, 'round', [])]}),
 ('E11', 'Lot cells mark the future tract', 'Early-born neocortical cells; in place before any mitral axon.', {'lot': 'path'}),
 ('E11.5', 'Sensory axons reach the forebrain', '', {'osn': 57}),
 ('E11.5', 'First mitral axons enter the LOT', '', {'axons': True, 'lot': 'axons'}),
 ('E12', 'LOT pioneers reach anterior piriform', '', {'ctx_cells': 3, 'ctx_solid': True, 'ctx_ticks': 1}),
 ('E12–13',
  'Mitral cells lie tangentially',
  'In the intermediate zone; no dendrites yet.',
  {'mitral': [(14, 205, 'flat', []), (58, 228, 'flat', []), (96, 238, 'flat', [])]}),
 ('E12–13', 'Sensory axons accumulate in the nerve layer', 'No synapses yet at E13.', {'osn': 70}),
 ('E12.5', 'First interneurons arrive', 'From the lateral ganglionic eminence.', {'gc': 2}),
 ('E13', 'First synapses in anterior piriform', '', {'ctx_syn': 1}),
 ('E13', 'Tufted cells start to be born', 'Until about E18; deep ones first.', {'tufted': 1}),
 ('E14', 'Mitral cells start to turn radial', '', {'mitral': [(25, 195, 'tilt', []), (62, 188, 'tilt', []), (98, 198, 'tilt', [])], 'vz_sq': 6}),
 ('E14',
  'First synapses at the nerve-layer border',
  'Ventromedial bulb first. Probably sensory axon onto mitral dendrite; the partners were not identified.',
  {'early_dend': 91, 'osn': 75, 'syn_dot': True}),
 ('E15', 'Sensory axons enter protoglomeruli', '', {'early_dend': 102, 'glom': 'proto', 'osn': 82, 'syn_dot': False}),
 ('E15',
  'Mitral dendrites reach several protoglomeruli each',
  '',
  {'early_dend': 0,
   'mitral': [(25, 177, 'round', [0, 1]), (45, 177, 'round', [1]), (62, 177, 'round', [1, 2]), (98, 177, 'round', [2])],
   'tufted': 2}),
 ('E15', 'LOT axons arborise in posterior piriform', '', {'ctx_cells': 5, 'ctx_ticks': 4}),
 ('E15–16', 'TH interneurons among the first in the outer layers', 'Placement inferred from birth order.', {'th': [(42, 84)]}),
 ('E16', 'Sensory synapses across the whole bulb', '', {'glom_syn': True}),
 ('E18', 'Granule cell genesis begins', 'Continues to about P20, then for life at a low rate.', {'gc': 5, 'vz_sq': 5}),
 ('E18', 'Mitral lateral dendrites emerge', '', {'rail': 1}),
 ('E18', 'First mitral→granule synapse', 'Excitatory half first; nothing inhibits back yet.', {'conn': [(0, 'B', 'm2g')]}),
 ('P0', 'Glomeruli formed', '', {'glom': 'full', 'glom_syn': False}),
 ('P0', 'Granule cells at about 10% of adult number', 'Rat.', {'gc': 7, 'vz_sq': 4}),
 ('P0', 'Mitral→granule synapses at about 10% of adult density', '', {'conn': [(0, 'B', 'm2g'), (1, 'A', 'm2g')], 'rail': 2}),
 ('P0', 'Calbindin periglomerular cells in place', 'Born mostly in late embryogenesis.', {'cb': [(78, 84)]}),
 ('P0', 'External tufted cells in place', 'Born late embryonic to perinatal.', {'etc': True}),
 ('P0', 'Sparse feedback from AON and anterior piriform', '', {'fb': 1}),
 ('P0', 'Noradrenergic fibres already present', 'Rat.', {'na': 22}),
 ('P0–2', 'Cholinergic fibres arrive', 'Caudal bulb first; mature pattern by P14.', {'ach': 14}),
 ('P1',
  'First reciprocal synapse',
  'Granule→mitral contact forms beside an existing mitral→granule contact on the same spine.',
  {'conn': [(0, 'B', 'rec'), (1, 'A', 'm2g')]}),
 ('P1–2', 'Feedback fibres enter the granule cell layer', 'Rat.', {'fb': 2}),
 ('P1–4', 'Serotonergic fibres grow in', 'Rat; dense by P8.', {'ht': 13}),
 ('P3',
  'Recurrent inhibition measurable',
  'Rat; weak, granule output still facilitating.',
  {'conn': [(0, 'B', 'rec'), (1, 'A', 'rec'), (2, 'B', 'm2g')], 'rail': 3}),
 ('P3', 'Spontaneous activity synchronous within each glomerulus', '', {'sync': True}),
 ('P3', 'Calretinin cells start to accumulate', 'Mostly born after birth.', {'cr': [(111, 84)]}),
 ('P3–7', 'Granule cell production peaks', 'These cells settle superficially and nearly all survive.', {'gc': 14, 'vz_new': 2, 'vz_sq': 2}),
 ('P3–6',
  'Mitral cells prune to one glomerulus: sister sets become discrete',
  '',
  {'mitral': [(25, 177, 'round', [0]), (45, 177, 'round', [1]), (62, 177, 'round', [1]), (98, 177, 'round', [2])]}),
 ('P6–9',
  'Feedback from amygdala, entorhinal cortex and ventral hippocampus appears',
  'At P12, feedback is 15–77% of adult, nearest sources first.',
  {'fb': 3}),
 ('P7', 'LOT myelination begins', 'Compact myelin from P9.', {'myelin': 1.4}),
 ('P7', 'Piriform layers Ia and Ib segregate', 'Rat.', {'ctx_lam': True}),
 ('P7–10', 'Sister mitral cells strongly coupled', 'Electrical coupling about 12%.', {'couple': 2.6}),
 ('P7–20', 'Periglomerular cells keep being added', '', {'cb': [(78, 84), (42, 99)], 'cr': [(111, 84), (8, 84), (78, 97)]}),
 ('P9–13', 'LOT myelination steepest', '', {'myelin': 2.2}),
 ('P10', 'Mitral lateral dendrites mature', '', {'rail': 4}),
 ('P14', 'LOT innervation of its targets complete', '', {'lot_done': True}),
 ('P15',
  'Mitral→granule synapses reach adult density',
  'Granule→mitral contacts lag behind.',
  {'conn': [(0, 'B', 'rec'), (1, 'A', 'rec'), (2, 'B', 'm2g'), (3, 'A', 'm2g'), (4, 'A', 'm2g'), (5, 'A', 'm2g')]}),
 ('P15',
  'Recurrent inhibition peaks',
  'Rat; about four times the P3 quanta.',
  {'conn': [(0, 'B', 'rec'), (1, 'A', 'rec'), (2, 'B', 'rec'), (3, 'A', 'rec'), (4, 'A', 'rec'), (5, 'A', 'rec')]}),
 ('P20', 'Granule cell genesis tapers', 'Population near adult size.', {'gc': 24, 'vz_new': 3, 'vz_sq': 0}),
 ('P9–21', 'Piriform excitatory synapses multiply', '', {'ctx_syn': 4}),
 ('P30',
  'Recurrent inhibition back at neonatal level',
  'Rat; synapses keep being added, cause unresolved.',
  {'conn': [(0, 'B', 'rec'), (1, 'A', 'weak'), (2, 'B', 'rec'), (3, 'A', 'weak'), (4, 'A', 'rec'), (5, 'A', 'weak')]}),
 ('P30', 'Sister coupling now weak', 'About 3%; a chemical sister-to-sister EPSC is present.', {'couple': 0.9}),
 ('by P49', 'Feedback at adult density', 'Not sampled between P12 and P49.', {'fb': 4}),
 ('Adult',
  'Adult-born granule cells keep integrating',
  'Basal input by about 10 days, reciprocal synapses by about 21 days; roughly half are lost.',
  {'new_gc': True})]
events = EVENTS
N = len(events)

# ---- citation shown with each event, keyed by its title
CITES = {'Adult-born granule cells keep integrating': 'Lemasson 2005; Whitman & Greer 2007',
 'Calbindin periglomerular cells in place': 'Batista-Brito 2008',
 'Calretinin cells start to accumulate': 'Batista-Brito 2008',
 'Cholinergic fibres arrive': 'Tufo 2022',
 'External tufted cells in place': 'Winpenny 2011',
 'Feedback at adult density': 'Kostka & Bitzenhofer 2022',
 'Feedback fibres enter the granule cell layer': 'Schwob & Price 1984a',
 'Feedback from amygdala, entorhinal cortex and ventral hippocampus appears': 'Kostka & Bitzenhofer 2022',
 'First interneurons arrive': 'Batista-Brito 2008; Tufo 2022',
 'First mitral axons enter the LOT': 'Walz 2006',
 'First mitral cells are born': 'Hinds 1968; Imamura 2011',
 'First mitral→granule synapse': 'Hinds & Hinds 1976',
 'First reciprocal synapse': 'Hinds & Hinds 1976',
 'First synapses at the nerve-layer border': 'Hinds & Hinds 1976; Blanchart 2008',
 'First synapses in anterior piriform': 'Martin-Lopez 2026, bioRxiv',
 'Glomeruli formed': 'Blanchart 2006; Tufo 2022',
 'Granule cell genesis begins': 'Hinds 1968',
 'Granule cell genesis tapers': 'Hinds 1968',
 'Granule cell production peaks': 'Lemasson 2005',
 'Granule cells at about 10% of adult number': 'Dietz 2011',
 'LOT axons arborise in posterior piriform': 'Martin-Lopez 2026, bioRxiv',
 'LOT innervation of its targets complete': 'Walz 2006',
 'LOT myelination begins': 'Collins 2018',
 'LOT myelination steepest': 'Collins 2018',
 'LOT pioneers reach anterior piriform': 'Martin-Lopez 2026, bioRxiv',
 'Lot cells mark the future tract': 'Sato 1998; Tomioka 2000',
 'Mitral cells lie tangentially': 'Blanchart 2006',
 'Mitral cells prune to one glomerulus: sister sets become discrete': 'Blanchart 2006; Fujimoto 2023; Sánchez-Guardado & Lois 2024',
 'Mitral cells start to turn radial': 'Blanchart 2006',
 'Mitral dendrites reach several protoglomeruli each': 'Malun & Brunjes 1996; Blanchart 2006',
 'Mitral lateral dendrites emerge': 'Blanchart 2006; Tufo 2022',
 'Mitral lateral dendrites mature': 'Tufo 2022',
 'Mitral→granule synapses at about 10% of adult density': 'Hinds & Hinds 1976; Dietz 2011',
 'Mitral→granule synapses reach adult density': 'Hinds & Hinds 1976; Dietz 2011',
 'Noradrenergic fibres already present': 'McLean & Shipley 1991',
 'Periglomerular cells keep being added': 'Batista-Brito 2008',
 'Piriform excitatory synapses multiply': 'Martin-Lopez 2026, bioRxiv',
 'Piriform layers Ia and Ib segregate': 'Schwob & Price 1984b',
 'Recurrent inhibition back at neonatal level': 'Dietz 2011',
 'Recurrent inhibition measurable': 'Dietz 2011',
 'Recurrent inhibition peaks': 'Dietz 2011',
 'Sensory axons accumulate in the nerve layer': 'Blanchart 2008',
 'Sensory axons enter protoglomeruli': 'Blanchart 2006',
 'Sensory axons reach the forebrain': 'Tufo 2022',
 'Sensory synapses across the whole bulb': 'Blanchart 2008',
 'Serotonergic fibres grow in': 'McLean & Shipley 1987',
 'Sister coupling now weak': 'Maher 2009',
 'Sister mitral cells strongly coupled': 'Christie 2005; Maher 2009',
 'Sparse feedback from AON and anterior piriform': 'Schwob & Price 1984a; Kostka & Bitzenhofer 2022',
 'Spontaneous activity synchronous within each glomerulus': 'Fujimoto 2023',
 'TH interneurons among the first in the outer layers': 'Batista-Brito 2008',
 'Tufted cells start to be born': 'Hinds 1968'}

# ---- bibliography
BIB = ['Batista-Brito R, Close J, Machold R et al. (2008). The distinct temporal origins of olfactory bulb interneuron subtypes. J Neurosci 28:3966-75. doi:10.1523/JNEUROSCI.5625-07.2008',
 'Blanchart A, De Carlos JA, López-Mascaraque L (2006). Time frame of mitral cell development in the mice olfactory bulb. J Comp Neurol 496:529-43. doi:10.1002/cne.20941',
 'Blanchart A, Romaguera M, García-Verdugo JM et al. (2008). Synaptogenesis in the mouse olfactory bulb during glomerulus development. Eur J Neurosci 27:2838-2846. '
 'doi:10.1111/j.1460-9568.2008.06283.x',
 'Christie JM, Bark C, Hormuzdi SG et al. (2005). Connexin36 mediates spike synchrony in olfactory bulb glomeruli. Neuron 46:761-72. doi:10.1016/j.neuron.2005.04.030',
 'Collins LN, Hill DL, Brunjes PC (2018). Myelination of the developing lateral olfactory tract and anterior commissure. J Comp Neurol 526:1843-1858. doi:10.1002/cne.24452',
 'Dietz SB, Markopoulos F, Murthy VN (2011). Postnatal development of dendrodendritic inhibition in the mammalian olfactory bulb. Front Cell Neurosci 5:10. doi:10.3389/fncel.2011.00010',
 'Fujimoto S, Leiwe MN, Aihara S et al. (2023). Activity-dependent local protection and lateral inhibition control synaptic competition in developing mitral cells in mice. Dev Cell 58:1221-1236.e7. '
 'doi:10.1016/j.devcel.2023.05.004',
 'Hinds JW (1968). Autoradiographic study of histogenesis in the mouse olfactory bulb. I. Time of origin of neurons and neuroglia. J Comp Neurol 134:287-304. doi:10.1002/cne.901340304',
 'Hinds JW, Hinds PL (1976). Synapse formation in the mouse olfactory bulb. I. Quantitative studies. J Comp Neurol 169:15-40. doi:10.1002/cne.901690103',
 'Imamura F, Ayoub AE, Rakic P et al. (2011). Timing of neurogenesis is a determinant of olfactory circuitry. Nat Neurosci 14:331-7. doi:10.1038/nn.2754',
 'Kostka JK, Bitzenhofer SH (2022). Postnatal development of centrifugal inputs to the olfactory bulb. Front Neurosci 16:815282. doi:10.3389/fnins.2022.815282',
 'Lemasson M, Saghatelyan A, Olivo-Marin JC et al. (2005). Neonatal and adult neurogenesis provide two distinct populations of newborn neurons to the mouse olfactory bulb. J Neurosci 25:6816-25. '
 'doi:10.1523/JNEUROSCI.1114-05.2005',
 'Maher BJ, McGinley MJ, Westbrook GL (2009). Experience-dependent maturation of the glomerular microcircuit. Proc Natl Acad Sci U S A 106:16865-70. doi:10.1073/pnas.0808946106',
 'Malun D, Brunjes PC (1996). Development of olfactory glomeruli: temporal and spatial interactions between olfactory receptor axons and mitral cells in opossums and rats. J Comp Neurol 368:1-16. '
 'doi:10.1002/(SICI)1096-9861(19960422)368:1<1::AID-CNE1>3.0.CO;2-7',
 'Martin-Lopez E, Li H, Spence NJ et al. (2026). Developmental timeline of the lateral olfactory tract innervation of piriform cortex. bioRxiv, preprint. doi:10.64898/2026.11.24.768942',
 'McLean JH, Shipley MT (1987). Serotonergic afferents to the rat olfactory bulb: II. Changes in fiber distribution during development. J Neurosci 7:3029-39. doi:10.1523/JNEUROSCI.07-10-03029.1987',
 'McLean JH, Shipley MT (1991). Postnatal development of the noradrenergic projection from locus coeruleus to the olfactory bulb in the rat. J Comp Neurol 304:467-77. doi:10.1002/cne.903040310',
 'Sánchez-Guardado L, Razavi P, Wang B et al. (2024). Projection neurons are necessary for the maintenance of the mouse olfactory circuit. eLife 13. doi:10.7554/eLife.90296',
 'Sato Y, Hirata T, Ogawa M et al. (1998). Requirement for early-generated neurons recognized by monoclonal antibody lot1 in the formation of lateral olfactory tract. J Neurosci 18:7800-10. '
 'doi:10.1523/JNEUROSCI.18-19-07800.1998',
 'Schwob JE, Price JL (1984a). The development of axonal connections in the central olfactory system of rats. J Comp Neurol 223:177-202. doi:10.1002/cne.902230204',
 'Schwob JE, Price JL (1984b). The development of lamination of afferent fibers to the olfactory cortex in rats, with additional observations in the adult. J Comp Neurol 223:203-22. '
 'doi:10.1002/cne.902230205',
 'Tomioka N, Osumi N, Sato Y et al. (2000). Neocortical origin and tangential migration of guidepost neurons in the lateral olfactory tract. J Neurosci 20:5802-12. '
 'doi:10.1523/JNEUROSCI.20-15-05802.2000',
 'Tufo C, Poopalasundaram S, Dorrego-Rivas A et al. (2022). Development of the mammalian main olfactory bulb. Development 149:dev200210. doi:10.1242/dev.200210',
 'Walz A, Omura M, Mombaerts P (2006). Development and topography of the lateral olfactory tract in the mouse: imaging by genetically encoded and injected fluorescent markers. J Neurobiol 66:835-46. '
 'doi:10.1002/neu.20266',
 'Whitman MC, Greer CA (2007). Synaptic integration of adult-generated olfactory bulb granule cells: basal axodendritic centrifugal input precedes apical dendrodendritic local circuits. J Neurosci '
 '27:9951-61. doi:10.1523/JNEUROSCI.1633-07.2007',
 'Winpenny E, Lebel-Potter M, Fernandez ME et al. (2011). Sequential generation of olfactory bulb glutamatergic neurons by Neurog2-expressing precursor cells. Neural Dev 6:12. '
 'doi:10.1186/1749-8104-6-12']

states = []
_st = copy.deepcopy(base)
for (_a, _t, _d, _upd) in events:
    _st = copy.deepcopy(_st); _st.update(_upd); states.append(_st)

# ---- drawing
def dend_geom(cell):
    (mx, my, shape, dend) = cell; n = len(dend); out = {}
    for i, g in enumerate(dend):
        off = (-2 + 4*i) if n > 1 else (0 if abs(GX[g]-mx) < 6 else (-3 if GX[g] > mx else 3))
        sx = mx + ((-1.5 + 3*i) if n > 1 else 0)
        out[g] = ([sx, GX[g] + off], [my-5, 103])
    return out

def _draw_panel_core(ax, x0, s, p, age, title, detail):
    first = p is None
    if first: p = base
    def col(c, new): return RED if new else c
    def L(xs, ys, c, lw=1.0, ls='-', z=2, a=1.0, new=False):
        ax.plot([x0+x for x in xs], ys, color=col(c, new), lw=lw*(1.5 if new else 1), ls=ls, zorder=z+(3 if new else 0), alpha=a, solid_capstyle='round')
    def C(x, y, r, fc, ec, lw=0.5, z=5, a=1.0, new=False):
        ax.add_patch(Circle((x0+x, y), r, fc=fc, ec=col(ec, new), lw=(max(lw, 1.3) if new else lw), zorder=z+(3 if new else 0), alpha=a))
    def R(x, y, w, fc, ec, angle=0, new=False):
        ax.add_patch(Rectangle((x0+x-w/2, y-w/2), w, w, angle=angle, rotation_point='center', fc=fc, ec=col(ec, new), lw=1.3 if new else 0.5, zorder=8 if new else 5))
    ax.add_patch(Rectangle((x0, 50), 130, 235, fc='none', ec=GRY, lw=0.6, zorder=1))
    for y in (75, 110, 165, 190, 255): L([0, 130], [y, y], '#B3B3B3', 0.5, (0, (2, 3)), 1)
    ax.text(x0+65, 36, age, ha='center', va='baseline', fontsize=10, fontweight='bold', color=INK)
    if s['osn']:
        for gx in GX:
            L([gx, gx], [50, s['osn']], COR, 1.5, z=3)
            if s['osn'] != p['osn']: L([gx, gx], [max(50, p['osn']), s['osn']], COR, 1.5, z=3, new=True)
    if s['syn_dot']:
        nw = not p['syn_dot']; L([25, 25], [75, 85], COR, 1.5, z=3, new=nw); C(25, 88, 3, col(COR, nw), COR, new=nw)
    gnew = s['glom'] != p['glom']
    if s['glom'] == 'proto':
        for gx in GX:
            ax.add_patch(Circle((x0+gx, 92), 10, fc='none', ec=col(COR, gnew), lw=1.4 if gnew else 1.0, ls=(0, (3, 2)), zorder=3))
            if s['glom_syn']: C(gx, 87, 2.2, col(COR, not p['glom_syn']), COR, 0.5, 4, new=not p['glom_syn'])
    if s['glom'] == 'full':
        for gx in GX: C(gx, 92, 10, CORF, COR, 0.8, 3, new=gnew)
    if s['sync']:
        sn = not p['sync']
        for gx in GX: ax.add_patch(Circle((x0+gx, 92), 12.6, fc='none', ec=col(INK, sn), lw=1.3 if sn else 0.7, ls=(0, (1, 1.5)), zorder=9 if sn else 4))
    ra, rb = RAIL[s['rail']]; pa, pb = RAIL[p['rail']]
    if ra:
        L([29, 33, ra], [174, 160, 160], PUR, 1.0, z=2); L([93, 88, rb], [174, 152, 152], PUR, 1.0, z=2)
        if s['rail'] != p['rail']:
            if pa is None:
                L([29, 33, ra], [174, 160, 160], PUR, 1.0, z=2, new=True); L([93, 88, rb], [174, 152, 152], PUR, 1.0, z=2, new=True)
            else:
                L([pa, ra], [160, 160], PUR, 1.0, z=2, new=True); L([pb, rb], [152, 152], PUR, 1.0, z=2, new=True)
    prev_round = {c[0]: c for c in p['mitral'] if c[2] == 'round' and c[3]}
    ax_x = []
    for cell in s['mitral']:
        (mx, my, shape, dend) = cell; cnew = cell not in p['mitral']
        pruned = shape == 'round' and mx in prev_round and set(prev_round[mx][3]) > set(dend)
        if pruned:
            pg = dend_geom(prev_round[mx])
            for g in prev_round[mx][3]:
                if g not in dend: ax.plot([x0+v for v in pg[g][0]], pg[g][1], zorder=7, **GHOST)
        for g, (xs, ys) in dend_geom(cell).items(): L(xs, ys, PUR, 1.0, z=4, new=cnew)
        if shape == 'round': C(mx, my, 5, PURF, PUR, 0.7, new=cnew)
        else: ax.add_patch(Ellipse((x0+mx, my), 12, 7, angle=(0 if shape == 'flat' else 45), fc=PURF, ec=col(PUR, cnew), lw=1.3 if cnew else 0.7, zorder=8 if cnew else 5))
        if s['axons']:
            axx = mx + (6 if shape == 'flat' else 0); ay = my + (0 if shape == 'flat' else 5)
            L([axx, axx], [ay, 259], PUR, 0.9, z=2, new=(not p['axons']) or (cnew and not dend)); ax_x.append(axx)
    if s['axons'] and ax_x: L([min(ax_x), 125, 125], [259, 259, 296], PUR, 0.9, z=2, new=not p['axons'])
    if s['tufted']:
        if s['tufted'] == 2: L([112, 101], [134, 102], PUR, 1.0, z=4, new=p['tufted'] != 2)
        C(113, 138, 3.5, PURF, PUR, 0.7, new=p['tufted'] == 0)
    if s['etc']: C(78, 106, 2.5, PURF, PUR, 0.6, new=not p['etc'])
    gcs = [(GC_COLS[c], GC_ROWS[r]) for (c, r) in GC_ORDER[:s['gc']]]
    for k, (gx, gy) in enumerate(gcs):
        C(gx, gy, 2.5, TEALF, TEAL, 0.5, new=(k >= p['gc']) or (s['new_gc'] and not p['new_gc'] and k == 22))
    for cn in s['conn']:
        (k, rail, kind) = cn; cnew = cn not in p['conn']
        gx, gy = gcs[k]; ry = 160 if rail == 'A' else 152
        if kind == 'weak':
            if cnew: ax.plot([x0+gx, x0+gx], [gy-2.5, ry+2.2], zorder=7, **GHOST)
            else: L([gx, gx], [gy-2.5, ry+2.2], TEAL, 0.8, z=3, a=0.35)
            C(gx, ry, 2.4, '#B9D9CF', INK, 0.6, 6, new=cnew)
        else:
            L([gx, gx], [gy-2.5, ry+2.2], TEAL, 0.8, z=3, new=cnew and not any(q[0] == k for q in p['conn']))
            C(gx, ry, 2.4, 'white' if kind == 'm2g' else TEAL, TEAL if kind == 'm2g' else INK, 0.9 if kind == 'm2g' else 0.6, 6, new=cnew)
    for pos in s['th']: R(pos[0], pos[1], 5.2, TEALF, TEAL, 45, new=pos not in p['th'])
    for pos in s['cb']: C(pos[0], pos[1], 2.5, TEALF, TEAL, new=pos not in p['cb'])
    for pos in s['cr']: R(pos[0], pos[1], 5, TEALF, TEAL, 0, new=pos not in p['cr'])
    if s['couple']:
        cn = s['couple'] != p['couple']
        if cn and p['couple'] > s['couple']: ax.plot([x0+54.5, x0+63.5], [112.5, 112.5], zorder=7, **GHOST)
        ax.plot([x0+56.2, x0+62], [109, 109], color=col(INK, cn), lw=s['couple'], zorder=9, solid_capstyle='butt')
    def stub(y, ln, pl, c, ls):
        if ln:
            nw = pl == 0; cc = col(c, nw)
            ax.plot([x0, x0+ln-3], [y, y], color=cc, lw=1.4*(1.3 if nw else 1), ls=ls, zorder=9 if nw else 6)
            ax.annotate('', xy=(x0+ln, y), xytext=(x0+ln-4, y), arrowprops=dict(arrowstyle='-|>', color=cc, lw=0, mutation_scale=7, shrinkA=0, shrinkB=0), zorder=9 if nw else 6)
    stub(212, s['na'], p['na'], NA_C, (0, (4, 1.5))); stub(106, s['ht'], p['ht'], HT_C, (0, (1, 1.2))); stub(187, s['ach'], p['ach'], ACH_C, (0, (3, 1, 1, 1)))
    for i, fx in enumerate(FBX[s['fb']]):
        nw = i >= p['fb']; cc = col(AMB, nw)
        ax.plot([x0+fx, x0+fx], [332, FBY[i]+4], color=cc, lw=1.2*(1.3 if nw else 1), zorder=9 if nw else 6)
        ax.annotate('', xy=(x0+fx, FBY[i]), xytext=(x0+fx, FBY[i]+5), arrowprops=dict(arrowstyle='-|>', color=cc, lw=0, mutation_scale=7, shrinkA=0, shrinkB=0), zorder=9 if nw else 6)
        C(fx, 335, 2.2, AMBF, AMB, new=nw)
    n_sq, n_new = s['vz_sq'], s['vz_new']; tot = n_sq + n_new
    slots = [12 + i*(106/max(1, tot-1)) for i in range(tot)] if tot > 1 else [65]
    kinds = ['sq']*tot
    for j in range(n_new): kinds[min(tot-1, 1 + 2*j) if n_sq else j] = 'new'
    while kinds.count('new') < n_new: kinds[kinds.index('sq')] = 'new'
    for sx, kd in zip(slots, kinds):
        if kd == 'new': C(sx, 270, 2.5, TEALF, TEAL)
        else: ax.add_patch(Rectangle((x0+sx-3, 267), 6, 6, fc=GRYF, ec=GRY, lw=0.5, zorder=5))
    ln = p['lot'] != s['lot'] or p['myelin'] != s['myelin']
    if s['lot'] == 'path':
        ax.add_patch(FancyBboxPatch((x0+26, 298), 102, 12, boxstyle='round,pad=2', fc='none', ec=col(GRY, ln), lw=1.2 if ln else 0.6, ls=(0, (3, 2)), zorder=2))
        for lx in (50, 77, 104): C(lx, 304, 2.5, GRYF, GRY, new=ln)
    elif s['lot'] == 'axons':
        ax.add_patch(FancyBboxPatch((x0+26, 298), 102, 12, boxstyle='round,pad=2', fc='#EEEDFE', ec=col(PUR, ln), lw=max(s['myelin'], 1.2 if ln else 0), zorder=2))
    cs = s['ctx_solid'] != p['ctx_solid']
    ax.add_patch(FancyBboxPatch((x0+2, 320), 126, 24, boxstyle='round,pad=2', fc='none', ec=col(GRY, cs), lw=1.2 if cs else 0.6, ls='-' if s['ctx_solid'] else (0, (3, 2)), zorder=2))
    TX = [50, 70, 90, 110]
    for i, tx in enumerate(TX[:s['ctx_ticks']]): L([tx, tx], [313, 327], PUR, 0.9, z=3, new=i >= p['ctx_ticks'])
    for i, tx in enumerate(TX[:s['ctx_syn']]): C(tx, 328.5, 2.0, PUR, PUR, 0.5, 6, new=i >= p['ctx_syn'])
    if s['ctx_lam']: L([30, 126], [332.5, 332.5], GRY, 0.7, (0, (2, 2)), 3, new=not p['ctx_lam'])
    for i, cx in enumerate([60, 100, 40, 80, 120][:s['ctx_cells']]): C(cx, 338.5, 2.4, GRYF, GRY, new=(i >= p['ctx_cells']) and not first)
    tl = textwrap.wrap(title, 25); dl = textwrap.wrap(detail, 31) if detail else []
    for i, t in enumerate(tl): ax.text(x0, 383 + 12.5*i, t, fontsize=8, fontweight='bold', color=INK, va='baseline')
    y1 = 383 + 12.5*len(tl) + 2
    for i, t in enumerate(dl): ax.text(x0, y1 + 10.5*i, t, fontsize=7, color='#444444', va='baseline')

_dp = _draw_panel_core

def draw_panel(ax, x0, s, p, age, title, detail):
    _dp(ax, x0, s, p, age, title, detail)
    pp = p or base
    if s.get('early_dend'):
        new = s['early_dend'] != pp.get('early_dend', 0)
        ax.plot([x0+25, x0+25], [190, s['early_dend']], color=(RED if new else PUR), lw=1.5 if new else 1.0, zorder=7 if new else 4, solid_capstyle='round')
    if s.get('lot_done'):
        new = not pp.get('lot_done')
        if new: ax.add_patch(Circle((x0+77, 304), 6.5, fc='white', ec=RED, lw=1.3, zorder=9))
        ax.text(x0+77, 304.5, "✓", ha='center', va='center', fontsize=9, fontweight='bold', color=CHECK, zorder=10)


LEGEND = [
 (lambda ax, x, y: (ax.plot([x-7, x-1], [y, y], color=RED, lw=1.6), ax.add_patch(Circle((x+4, y), 2.5, fc='white', ec=RED, lw=1.3))), "New or changed in this frame"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], **GHOST), "Removed or weakened in this frame"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 5, fc=PURF, ec=PUR, lw=0.7)), "Mitral / tufted cell"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=PUR, lw=1.0), "Dendrite, axon"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.5, fc=TEALF, ec=TEAL, lw=0.5)), "Granule / calbindin cell"),
 (lambda ax, x, y: ax.add_patch(Rectangle((x-2.6, y-2.6), 5.2, 5.2, angle=45, rotation_point='center', fc=TEALF, ec=TEAL, lw=0.5)), "TH cell"),
 (lambda ax, x, y: ax.add_patch(Rectangle((x-2.5, y-2.5), 5, 5, fc=TEALF, ec=TEAL, lw=0.5)), "Calretinin cell"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.4, fc='white', ec=TEAL, lw=0.9)), "Mitral→granule synapse only"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.4, fc=TEAL, ec=INK, lw=0.6)), "Reciprocal synapse"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.4, fc='#B9D9CF', ec=INK, lw=0.6)), "Synapse not contributing"),
 (lambda ax, x, y: ax.plot([x-6, x+6], [y, y], color=INK, lw=2.6), "Sister electrical coupling"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 5.5, fc='none', ec=INK, lw=0.7, ls=(0, (1, 1.5)))), "Glomerulus-wide synchrony"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=COR, lw=1.5), "Sensory axon, glomerulus"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=AMB, lw=1.2), "Cortical feedback"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=NA_C, lw=1.4, ls=(0, (4, 1.5))), "Noradrenaline"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=HT_C, lw=1.4, ls=(0, (1, 1.2))), "Serotonin"),
 (lambda ax, x, y: ax.plot([x-7, x+7], [y, y], color=ACH_C, lw=1.4, ls=(0, (3, 1, 1, 1))), "Acetylcholine"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.0, fc=PUR, ec=PUR, lw=0.5)), "Synapse in piriform"),
 (lambda ax, x, y: ax.add_patch(Rectangle((x-3, y-3), 6, 6, fc=GRYF, ec=GRY, lw=0.5)), "Progenitor"),
 (lambda ax, x, y: ax.add_patch(Circle((x, y), 2.5, fc=GRYF, ec=GRY, lw=0.5)), "Lot cell / cortical neuron")]
LEGEND.append((lambda ax, x, y: ax.text(x, y+0.5, "\u2713", ha='center', va='center', fontsize=9, fontweight='bold', color=CHECK), "LOT innervation complete"))

def draw_frame(i, fs=1.0):
    age, title, detail, _ = events[i]
    fig = plt.figure(figsize=(FW*FU, FH*FU))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, FW); ax.set_ylim(FH, 0); ax.set_aspect('equal'); ax.axis('off')
    X0 = 72
    for lab, y in (("ONL", 66), ("GL", 96), ("EPL", 141), ("MCL", 181), ("GCL", 226), ("VZ / RMS", 274), ("LOT", 308), ("Cortex", 336)):
        ax.text(X0-8, y, lab, ha='right', va='baseline', fontsize=9*fs, color='#444444')
    draw_panel(ax, X0, states[i], states[i-1] if i else None, "", "", "")
    TXT = 232
    ax.text(TXT, 50, age, fontsize=22*fs, fontweight='bold', color=INK, va='baseline')
    for j, t in enumerate(textwrap._ow(title, 50)): ax.text(TXT, 78 + 20*j, t, fontsize=14*fs, fontweight='bold', color=INK, va='baseline')
    for j, t in enumerate(textwrap._ow(detail, 72) if detail else []): ax.text(TXT, 122 + 14*j, t, fontsize=10.5*fs, color='#444444', va='baseline')
    ax.text(TXT, 156, "(" + CITES[title] + ")", fontsize=10*fs, color='#444444', style='italic', va='baseline')
    half = (len(LEGEND)+1)//2
    for j, (d, label) in enumerate(LEGEND):
        lx = TXT + (0 if j < half else 205); ly = 180 + 17*(j if j < half else j-half)
        d(ax, lx+8, ly); ax.text(lx+22, ly+3.2, label, fontsize=8.5*fs, color=(RED if j < 2 else INK), va='baseline')
    ax.plot([X0, FW-20], [376, 376], color='#D1D1D1', lw=2.0, solid_capstyle='round')
    ax.plot([X0, X0 + (FW-20-X0)*i/(N-1)], [376, 376], color=GRY, lw=2.0, solid_capstyle='round')
    ax.add_patch(Circle((X0 + (FW-20-X0)*i/(N-1), 376), 3.2, fc=INK, ec=INK, zorder=5))
    ax.text(X0-8, 379, f"{i+1} / {N}", ha='right', va='baseline', fontsize=8*fs, color='#444444')
    return fig

def bib_text(ax, entries, x, y, width_chars, fontsize, lh, gap):
    for e in entries:
        for t in textwrap._ow(e, width_chars, subsequent_indent="    ", break_long_words=True, break_on_hyphens=False):
            ax.text(x, y, t, fontsize=fontsize, color=INK, va='baseline'); y += lh
        y += gap
    return y

def draw_bib(page):
    fig = plt.figure(figsize=(FW*FU, FH*FU))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, FW); ax.set_ylim(FH, 0); ax.set_aspect('equal'); ax.axis('off')
    ax.text(30, 44, f"Sources ({page+1} of 2)", fontsize=18, fontweight='bold', color=INK, va='baseline')
    ent = BIB[:13] if page == 0 else BIB[13:]
    bib_text(ax, ent[:7], 30, 72, 74, 8, 10, 6); bib_text(ax, ent[7:], 335, 72, 74, 8, 10, 6)
    return fig

def draw_title(credit=False):
    fig = plt.figure(figsize=(FIGW, FIGH))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, FW); ax.set_ylim(FH, 0); ax.set_aspect('equal'); ax.axis('off')
    ax.text(FW/2, 150, "Timeline of the development", ha='center', fontsize=34, fontweight='bold', color=INK)
    ax.text(FW/2, 190, "of the olfactory bulb", ha='center', fontsize=34, fontweight='bold', color=INK)
    ax.text(FW/2, 232, "Mouse, embryonic day 10.5 to adult", ha='center', fontsize=16, color='#444444')
    ax.text(FW/2, 256, "Bulb neurons, the lateral olfactory tract and cortical feedback, one event per frame", ha='center', fontsize=12, color='#444444')
    ax.plot([FW/2-150, FW/2-136], [296, 296], color=RED, lw=2.2); ax.add_patch(Circle((FW/2-128, 296), 3.2, fc='white', ec=RED, lw=1.6))
    ax.text(FW/2-118, 299.5, "new or changed in the frame", fontsize=11, color=RED, va='baseline')
    ax.plot([FW/2+38, FW/2+56], [296, 296], **dict(GHOST, lw=1.8))
    ax.text(FW/2+64, 299.5, "removed or weakened", fontsize=11, color=RED, va='baseline')
    ax.text(FW/2, 366, ("Built by Claude Fable 5.2 on 14 Dec 2026  \u00b7  " if credit else "") + "version " + VERSION,
            ha='center', va='baseline', fontsize=8, color='#6B6B6B')
    return fig

def draw_title_pdf():
    return draw_title(credit=True)

def build(path="figures/ob_development_tapestry.png", dpi=170):
    n = len(events); HH = 520; total_w = X_START + n*PITCH + 190 + 850
    fig = plt.figure(figsize=(total_w*U, HH*U))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, total_w); ax.set_ylim(HH, 8); ax.set_aspect('equal'); ax.axis('off')
    for lab, y in (("ONL", 66), ("GL", 96), ("EPL", 141), ("MCL", 181), ("GCL", 226), ("VZ / RMS", 274), ("LOT", 308), ("Cortex", 336)):
        ax.text(X_START-8, y, lab, ha='right', va='baseline', fontsize=8, color='#444444')
    prev = None; ib = None
    for i, (age, title, detail, upd) in enumerate(events):
        draw_panel(ax, X_START + i*PITCH, states[i], prev, age, title, (detail + " " if detail else "") + "(" + CITES[title] + ")"); prev = states[i]
        if ib is None and age.startswith('P'): ib = i
    xb = X_START + ib*PITCH - 10
    ax.plot([xb, xb], [44, 366], color='#878787', lw=0.8, ls=(0, (5, 3)), zorder=1)
    ax.text(xb, 24, "birth", ha='center', va='baseline', fontsize=8, color='#444444')
    ax.annotate('', xy=(X_START + n*PITCH - 15, 362), xytext=(X_START, 362), arrowprops=dict(arrowstyle='->', color=GRY, lw=1.0))
    lx = X_START + n*PITCH + 6
    for j, (d, label) in enumerate(LEGEND):
        d(ax, lx+8, 52+16*j); ax.text(lx+22, 52+16*j+3, label, fontsize=7, color=(RED if j < 2 else INK), va='baseline')
    bx = lx + 195
    ax.text(bx, 40, "Sources", fontsize=10, fontweight='bold', color=INK, va='baseline')
    for c, part in enumerate((BIB[:9], BIB[9:18], BIB[18:])): bib_text(ax, part, bx + 278*c, 58, 60, 6.5, 8.6, 4.5)
    fig.savefig(path, dpi=dpi, facecolor='white')
    return fig, total_w



def main(skip_video=False):
    # strip
    fig, _ = build(path=str(OUT / "ob-dev-timeline-strip.png")); plt.close(fig)
    # PDF: title page, one page per event, sources
    with PdfPages(OUT / "ob-dev-timeline.pdf") as pdf:
        fig = draw_title_pdf(); pdf.savefig(fig, facecolor="white"); plt.close(fig)
        for i in range(N + 2):
            fig = draw_frame(i) if i < N else draw_bib(i - N)
            pdf.savefig(fig, facecolor="white"); plt.close(fig)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        # GIF
        seq = [(draw_title_pdf, 5000)] + [((lambda i=i: draw_frame(i)), 1600 if i < N - 1 else 4000) for i in range(N)] + [((lambda p=p: draw_bib(p)), 8000) for p in range(2)]
        frames = []
        for j, (fn, ms) in enumerate(seq):
            fig = fn(); fp = td / f"g{j:02d}.png"; fig.savefig(fp, dpi=1320 / FIGW, facecolor="white"); plt.close(fig)
            frames.append(Image.open(fp).convert("P", palette=Image.ADAPTIVE, colors=128))
        frames[0].save(OUT / "ob-dev-timeline.gif", save_all=True, append_images=frames[1:], duration=[ms for _, ms in seq], loop=0, optimize=True)
        # 4K video: one short clip per frame, then joined without re-encoding
        ff = shutil.which("ffmpeg")
        if skip_video or not ff:
            print("video skipped" if skip_video else "ffmpeg not found: video skipped"); return
        figs = [("title", draw_title, 5.0)] + [(f"e{i:02d}", (lambda i=i: draw_frame(i)), 2.0 if i < N - 1 else 4.0) for i in range(N)] + [(f"b{p}", (lambda p=p: draw_bib(p)), 8.0) for p in range(2)]
        enc = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-g", "60", "-pix_fmt", "yuv420p"]
        clips = []
        for name, fn, dur in figs:
            fig = fn(); fp = td / f"{name}.png"; fig.savefig(fp, dpi=DPI4K, facecolor="white"); plt.close(fig)
            im = Image.open(fp)
            if im.size != (3840, 2160):
                cv = Image.new("RGB", (3840, 2160), "white"); cv.paste(im.convert("RGB").crop((0, 0, min(3840, im.width), min(2160, im.height))), (0, 0)); cv.save(fp)
            clip = td / f"{name}.mp4"
            subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", "30", "-i", str(fp), "-vf", f"format=yuv420p,loop=-1:1,trim=duration={dur}", *enc, str(clip)], check=True)
            clips.append(clip)
        (td / "list.txt").write_text("".join(f"file '{c}'\n" for c in clips))
        part = OUT / "ob-dev-timeline-4k.part.mp4"
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(td / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(part)], check=True)
        os.replace(part, OUT / "ob-dev-timeline-4k.mp4")


if __name__ == "__main__":
    main(skip_video="--skip-video" in sys.argv)
