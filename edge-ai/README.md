# EdgeAI 3.0 application

Integrates `edgeRR` (RX telemetry) with heart rate over BLE or `heart_rate/data` MQTT; emits `edgeAI` assessments at 1 Hz and five-minute summaries. Local dashboard, SQLite/JSONL storage, export tools and synthetic examples are included.

## Demo

```bash
python -m pip install -r requirements.txt
python run_edgeai.py --mode demo --seconds 360 --fast
python -m unittest discover -s tests -p "test_*.py"
```

For live operation, set your MQTT host/port, own BLE device MAC and desired configuration in `config.json` locally. The packaged config uses localhost and a placeholder BLE address. Do not commit real credentials or patient data. Set the MQTT password using the environment variable defined by the config. Use `--mode live --mqtt-only` when another service publishes heart-rate messages; otherwise configure BLE. Ollama/Qwen is optional for local summary generation. The application uses deterministic quality/threshold logic for assessments, not an LLM classifier.

Original example payloads are synthetic; the included tests cover selected local functionality rather than the full upstream firmware integration suite. See `docs/` for additional original technical documentation. The cloud Firebase bridge is not part of this source package.
