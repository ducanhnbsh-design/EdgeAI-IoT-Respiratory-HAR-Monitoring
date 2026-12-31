# ML501 and HAR4 research

This is a curated copy of the supplied research release, preserving the relative locations of training code, model export scripts, notebook and selected primary sketches.

- `train_model.py` and `rr_ml/`: respiratory-rate preprocessing, feature extraction, training, nested LOSO and export.
- `train_har4.py`: four-class activity recognition using the original accelerometer samples.
- `export_rx_ml501.py`: generate and synchronize the embedded model headers.
- `outputs/rr_model.joblib`, `outputs/har4/har4_model.joblib`: original saved models. Load only files from trusted sources, since joblib uses pickle-based deserialization.
- Notebook execution outputs have been removed so that unpublished person-level results and local paths are not published inadvertently. Selected aggregate figures are available in `../results/`.

**Full reproduction:** restore the authorized original dataset and catalog (`data/raw_data.zip`, `data/records.csv`, `data/subject_aliases.json`) from the research release, plus other original supporting data and historical firmware if required for individual analysis sections. The public package does not contain raw recordings, manifests with participant names, OOF predictions, diagnostic caches or the full historical report-generation layout. Some original notebooks and helper scripts reference these omitted artifacts; they are provided for methodology review, not guaranteed one-command reproduction.

Install `requirements.txt` in a separate virtual environment. See `PHUONG_PHAP.md` and `HUONG_DAN_RX_ML501.md` for original methodology and firmware instructions. Historical verification records remain in `../results/verification/`; they predate publication sanitization.
