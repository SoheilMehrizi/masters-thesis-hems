"""Repository paths for development tooling, independent of simulator packages."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'docs/site'
LITERATURE = ROOT / 'research/literature'
LITERATURE_INVENTORY = LITERATURE / 'inventory.json'
LITERATURE_ANALYSES = LITERATURE / 'analyses'
FIGURE_MANIFEST = LITERATURE / 'manifests/figure-views.json'
EXTRACTED_TEXT = LITERATURE / 'extracted_text'
PROPOSAL_PREVIEWS = ROOT / 'outputs/document_previews/proposals'


def publish_literature_metadata():
    """Publish snapshots while retaining a single canonical research source."""
    import shutil
    destination = SITE / 'literature'
    destination.mkdir(parents=True, exist_ok=True)
    for source, name in [(LITERATURE_INVENTORY, 'inventory.json'),
                         (FIGURE_MANIFEST, 'figure-views.json')]:
        if source.exists():
            shutil.copyfile(source, destination / name)
