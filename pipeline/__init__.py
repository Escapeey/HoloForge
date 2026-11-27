"""Asset set → model.

``assets/<id>/card.json`` and ``assets/<id>/source/`` describe one card; ``pipeline.build`` turns the set into
``models/<id>/`` — geometry, art layers, identity text and parallax. Nothing about *how the card shines* is
stored in the model: holographic looks are effect packs (``effects/<id>/effect.json``) that the demo applies at
run time.
"""
from pathlib import Path

#: Repository root (the package lives in ``<repo>/pipeline``).
REPO = Path(__file__).resolve().parents[1]
