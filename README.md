# EdgeAI IoT for Respiratory Rate and Human Activity Monitoring

**Wearable Wi-Fi CSI sensing, embedded machine learning, BLE/MQTT telemetry and local health-monitoring analytics**

A research and engineering project at Phenikaa University exploring an IoT system for basic activity and respiratory-rate monitoring during home rehabilitation. The system combines a body-worn Wi-Fi link and accelerometry to estimate respiratory rate (RR) and classify human activities (HAR), with an ESP32 gateway, heart-rate integration and a monitoring interface.

[Tóm tắt tiếng Việt](docs/GIOI_THIEU_VI.md)

> Research prototype — not a medical device, diagnostic system or clinically validated monitoring solution.

![System architecture from the project report](docs/figures/system_architecture.png)

## 1. Engineering objectives

- Acquire Wi-Fi Channel State Information (CSI) and motion data from a shoulder-to-waist wearable link.
- Run signal processing, respiratory regression and activity classification directly on an ESP32/ESP32-S3 receiver.
- Integrate embedded telemetry with heart-rate data using BLE and MQTT.
- Evaluate algorithms with subject-disjoint validation, report errors and export trained models to C++ firmware.
- Present near-real-time measurements, data-quality information and five-minute summaries through a local EdgeAI application.

## 2. System architecture

| Layer | Implementation |
|---|---|
| Sensing | Shoulder ESP32 Wi-Fi transmitter; waist ESP32-S3 receiver + MPU6500 (alternative ESP32 + ADXL345); Mi Band 5 heart-rate input |
| Embedded processing | Nominal 50 Hz sampling/UDP traffic, CSI preprocessing, 60 s RR window with 1 s reporting step, 50 ACC samples per HAR window |
| Edge communication | TX → RX: Wi-Fi/UDP; RX → gateway: BLE; gateway → broker: MQTT |
| PC edge application | Python, BLE/MQTT ingestion, data-quality-aware assessment/aggregation, SQLite/JSONL, local web interface |
| Reporting | Qwen via local Ollama, optional five-minute textual summaries; deterministic assessment remains separate |
| Cloud visualization | MQTT → Node.js → Firebase → web dashboard, documented in the course report; the cloud bridge and Firebase deployment source are not supplied in this repository |

![Body-worn sensor arrangement as depicted in the report](docs/figures/wearable_placement.png)

The ML501 firmware is the primary embedded implementation in this repository. The gateway sketch includes a buzzer and legacy fall-event logic. These are separate from the four-class HAR model and are not validated by its accuracy metric.

## 3. Embedded machine learning

| Parameter | RR60 regression | HAR4 classification |
|---|---|---|
| Model | Extra Trees, 64 trees | Random Forest, 64 trees |
| Input | 36 features from a 60-second CSI/ACC window | 24 features from 50 native accelerometer samples |
| Output | Respiratory rate (breaths/min) | Lying, sitting, standing, walking |
| Training corpus | 501 eligible recordings | 456 recordings, 13,943 windows |
| Model ID | `43d7565201aa3a34` | `e5fec74372a1e02b` |
| Deployment | Exported C++ tree tables in RX firmware | Exported C++ tree tables in RX firmware |

The RR pipeline uses causal filtering, aggregation on a 10 Hz analysis grid, and signal-quality checks. The HAR pipeline uses original acceleration samples in g. RR updates are scheduled at one-second intervals after a valid 60-second window; an update may reuse overlapping data and does not represent an independent new measurement.

![CSI before and after preprocessing](results/figures/truoc_sau_loc.png)

## 4. Experimental results

The supplied evaluation uses recordings rather than an independently conducted clinical trial. The RR evaluation uses nested leave-one-person-out (LOSO); HAR uses LOSO with fixed hyperparameters. The 21 recordings with unknown participant identity are included only in final RR fitting, not subject-disjoint evaluation.

| Metric | Reported result | Evaluation population |
|---|---:|---|
| RR mean absolute error (MAE) | **2.987 breaths/min** | 480 recordings, 9 people |
| RR root mean square error (RMSE) | **4.098 breaths/min** | Same 480 recordings |
| RR estimates within ±3 breaths/min | 63.13% | Same 480 recordings |
| RR estimates within ±5 breaths/min | 82.50% | Same 480 recordings |
| HAR4 accuracy | **64.78%** | 13,943 windows, 9 people |
| HAR4 balanced accuracy | 65.66% | Same windows |

### Respiratory rate error by activity

| Activity | Recordings | MAE (breaths/min) |
|---|---:|---:|
| Lying | 126 | 1.692 |
| Sitting | 96 | 1.830 |
| Standing | 94 | 2.285 |
| Walking | 142 | 5.246 |

The remaining 22 evaluation recordings have unclear or conflicting activity labels; they remain included in the overall RR metric. Motion is a significant challenge; walking produces the highest MAE among the four labeled activities.

![Comparison of RR methods on the same evaluation set](results/figures/ML_DSP_cung_tap.png)

![RR agreement and Bland–Altman analysis](results/figures/RR_tuong_quan_Bland_Altman.png)

![HAR4 confusion matrix, subject-disjoint evaluation](results/figures/ma_tran_HAR_4_hanh_dong.png)

**Reference data:** [aggregate RR metrics](results/rr_evaluation.json), [HAR4 metrics](results/har4_evaluation.json), [activity-wise errors](results/tables/sai_so_hoat_dong_thong_nhat.csv), [all selected figures](results/figures/).

### Embedded verification

The supplied build and host-verification records report successful compilation for both ML501 RX targets using ESP32 Arduino core 3.0.7 and NimBLE-Arduino 2.3.6. The original host parity check reports consistent HAR4 predictions across 13,943 feature windows and a maximum RR C++/Python discrepancy of approximately 1.43 × 10⁻⁶ breaths/min on 501 model vectors.

| Target | Program size | Global SRAM | Application partition |
|---|---:|---:|---:|
| ESP32-S3 + MPU | 2,127,869 B | 52,040 B | 3,145,728 B |

These are historical records for the supplied original source, not fresh hardware tests of this curated package. The source has since been sanitized for publication; rebuild the configured sketches before deployment. The reported SRAM is compile-time global allocation, not measured free heap at runtime.

[Build record](results/verification/arduino_build_rx_ml501.json) · [Model parity record](results/verification/verification_rx_ml501.json)

## 5. Hardware design

![RX schematic](docs/figures/rx_schematic.png)

![RX PCB layouts](docs/figures/rx_pcb_views.png)

Editable EasyEDA [schematic](hardware/easyeda/rx_schematic.json) and [PCB](hardware/easyeda/rx_pcb.json) are included. They are reference hardware design files, not independently verified manufacturing outputs. The schematic uses a MPU9250 symbol; the project report identifies MPU6500 as the selected IMU. Verify the actual module footprint, pinout and voltage compatibility before fabrication.

See [hardware design and wiring](hardware/README.md).

## 6. Monitoring interface

The supplied report shows a normal-state dashboard and an alert-state interface. These are report captures, not a new live demonstration.

![Monitoring dashboard captured in the project report](docs/figures/web_monitoring.jpeg)

![Alert-state dashboard captured in the project report](docs/figures/web_alert.jpeg)

The included Python EdgeAI application contains its own local web dashboard, configurable RR and HR assessment, and optional local-language-model summarization. The separate cloud dashboard implementation is documented but not included.

## 7. Repository structure

| Directory | Contents |
|---|---|
| [research/arduino/](research/arduino/) | Primary TX, two alternative ML501 RX targets, model-aware gateway |
| [research/rr_ml/](research/rr_ml/) | CSI signal processing, feature extraction, RR training and model export |
| [research/](research/) | HAR training, model export, notebook, analysis scripts and original technical notes |
| [research/models/](research/models/) | Embedded C++ model exports |
| [research/outputs/](research/outputs/) | Saved trained models and model representation |
| [edge-ai/](edge-ai/) | Python application, MQTT/BLE, local dashboard, schemas, tests and synthetic examples |
| [hardware/](hardware/) | EasyEDA hardware design and wiring documentation |
| [results/](results/) | Aggregate results, plots and historical verification records |
| [docs/](docs/) | Architecture, data flow, report figures and publication notes |
| [experimental/Waist/](experimental/Waist/) | Independently supplied nine-activity firmware; not part of HAR4 validation |

## 8. Getting started

### Explore the project without hardware
From the `edge-ai` directory, using Python 3.11–3.13:

```bash
python -m venv .venv
# Activate the environment using the shell's normal activation command
python -m pip install -r requirements.txt
python run_edgeai.py --mode demo --seconds 360 --fast
python -m unittest discover -s tests -p "test_*.py"
```

The demo uses synthetic data; it does not require a sensor or MQTT broker. For live use, fill in your own broker and BLE configuration. Never publish live credentials or health recordings.

### Deploy firmware
1. Install Arduino ESP32 core 3.0.7 and NimBLE-Arduino 2.3.6.
2. Configure a matching TX/RX Wi-Fi AP SSID and password; set your local broker/Wi-Fi credentials on the gateway.
3. Choose the correct RX: [ESP32-S3 + MPU](research/arduino/RX_Phu_S3_MPU_ML501/) or [ESP32 + ADXL345](research/arduino/RX_Waist_ML501/).
4. Select Huge APP (3MB No OTA) on compatible 4 MB flash boards, then Verify/Upload.
5. Check the RX model IDs and telemetry on Serial/MQTT. See [firmware setup](research/HUONG_DAN_RX_ML501.md), [wiring](hardware/README.md) and [deployment notes](docs/DEPLOYMENT.md).

### Reproduce the research
The [analysis notebook](research/Phan_Tich_Nhip_Tho_Tai_Bien.ipynb), training scripts and trained model are included. The raw health-recording dataset, participant manifests and cached feature arrays are deliberately excluded. Full retraining/reproduction requires those authorized source files, the matching dataset catalog and original layout (see [research notes](research/README.md)). The published results can be inspected without raw data.

## 9. Limitations and next steps

- Subject-disjoint evaluation shows motion sensitivity and substantial between-person variation; HAR4 is not a nine-class classifier.
- No new physical-board test, end-to-end cloud deployment verification or independent clinical validation was performed for this package.
- Legacy fall/running logic, heart-rate decoding, the threshold policy and AI-generated summaries require independent validation. They should not be interpreted as medical advice.
- Improve motion-artifact filtering, subject coverage, hardware timing and long-duration reliability before any real-world care use.

## 10. Provenance

Compiled from the supplied November 2026 Phenikaa University IoT course report, ML501/HAR4 research source package, EdgeAI 3.0 package, EasyEDA design exports and separate waist firmware. This repository presents project-level work, not a claim of sole authorship. Source figures and model metrics retain their original experimental scope. See [publication and version notes](docs/PROVENANCE.md). No open-source license has been assigned; confirm ownership and permission before making the repository public.
