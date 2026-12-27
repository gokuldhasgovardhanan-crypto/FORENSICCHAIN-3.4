# FORENSICCHAIN 2.3 • AI evaluation notes

## Scope

This is a local CPU research release for synthetic data. No live database content, private archive objects or user photographs were used to train the models. The code and weights ship in this ZIP. The hosted service has not been updated. Performance on real evidence remains unknown.

## What runs

| Module | Method | Interpretation |
|---|---|---|
| Classification | Frozen TorchVision MobileNetV3 Small, 160×160 RGB input, 576 pooled features and a four-way trained linear head | A human-entered category remains authoritative. Softmax is uncalibrated. There is no unknown class. |
| Seal reading | PaddleOCR PP-OCRv4 detector and recognizer using RapidOCR ONNX Runtime on CPU | Requires one unique alphanumeric candidate containing digits at a score of at least 0.80. Unclear readings require review. Manual input stays separate. Tesseract is a fallback when the primary engine fails. |
| PatchCore | Local pooling from two intermediate MobileNetV3 layers, unit normalization, greedy 256-vector coreset, nearest-neighbor distances on a 10×10 grid | The largest patch distance is compared to the 95th percentile of 16 validation maxima. This is a compact PatchCore variant without image-level score reweighting. |
| Visual fingerprinting | Shared 576→128→48 projection trained with contrastive loss, normalized embeddings, pair cosine similarity | The threshold maximizes validation accuracy. Same-class negatives are used. A similar pattern cannot establish individual identity. |
| Physical condition | ORB/SIFT correspondences, affine alignment, valid-overlap mask, local SSIM, absolute differences, morphological filtering and connected components | Changes may result from lighting, angle, cropping or occlusion. Weak object alignment yields an inconclusive result. Same-size seal fallback is explicitly labeled. |
| Review | Model scores, visual maps, geometry, OCR, input hashes and artifact identifiers are stored with the inspection result | The synthetic classifier, pair score and PatchCore score are advisory. Existing review rules, including OCR mismatches and visible changes, can create exceptions. The model heads never change custody. |

## Evaluation

The dataset generator creates stylized silhouettes with identity-specific patterns. The same drawing templates are used throughout. Objects are split by generated identity before pairing. Each identity has two augmented views. Training uses 80 identities, validation 24, and testing 40. AdamW runs for 60 epochs. The plot samples loss every five epochs. The pair threshold is tuned on the validation partition. Test confusion matrices are stored in weights/evaluation.json with actual rows and predicted columns.

| Test | Observed result |
|---|---|
| Four-category classification | 80/80 correct across 80 generated views of 40 identities |
| Siamese comparison | 40/40 positive pairs and 39/40 negative pairs classified correctly |
| PatchCore alteration screening | 20/20 altered views flagged and 10/20 unchanged views flagged |
| OCR on clean labels | 12/12 exact readings on the generated clean serial template |

PatchCore used 24 normal training views. The test partition includes 20 serials with one unchanged and one altered view per serial. Every alteration uses the same occlusion pattern. The 50% false-positive rate makes this threshold unsuitable for automatic decisions. All reported scores describe this generator only. The OCR test does not establish resistance to partial occlusion. In the included inspection preview, the obscured final digit is absent from the recognized string despite a high reading score. Repeat training uses the same generator and fixed partitions. It is a reproducibility check, not independent validation.

## Reading the maps

- PatchCore uses the current seal image. Brightness increases with nearest-patch distance and saturates at 1.5 times the test configuration threshold.
- Classification uses the current object image. Positive class-weighted activations from the final feature grid are normalized by that image's maximum. Brightness cannot be compared between different images.
- Condition maps show clipped 1 minus local SSIM on aligned reference coordinates. Non-overlap is suppressed. The percentage changed is calculated separately using both intensity and SSIM thresholds.
- The API renders stored measurements on authorized source images. It does not recompute old predictions with newer weights. Missing inputs and older inspections can have no maps.

## Training and deployment

In Model registry, a supervisor can launch a repeat training run. No evidence files are read. Each run writes a new heads.pt, evaluation.json and run.json under FC23_RUNS or the API account's .fc23-runs directory. Compose retains this directory in a volume. The UI shows the latest eight runs. Only one training process runs per shared lock directory. A crash requires a new run. Training uses a background task in the API process, so reserve sufficient CPU and memory. The active bundle stays unchanged. Training on external datasets and automatic promotion are outside this release.

To train independently on Linux with the application dependencies installed, run the following from the project root.

~~~bash
python -m ai_engine.training ./candidate-23
~~~

The active artifacts are weights/mobilenet.pth, heads.pt and evaluation.json. Model loading checks a pinned backbone SHA-256 and a paired report hash. Keep artifacts and reports read-only to untrusted users. Hashes alone cannot establish who produced the files.

The backbone is the TorchVision MobileNetV3 Small ImageNet checkpoint from https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth. See weights/TORCHVISION-LICENSE for the code license. Review dataset and pretrained model terms before redistribution or commercial use. PP-OCRv4 ONNX assets are supplied by the installed rapidocr-onnxruntime package. Each detector and recognizer digest is checked before loading.

## Verification environment

Python 3.12, PyTorch 2.8.0 CPU, TorchVision 0.23.0 CPU, OpenCV 4.13, RapidOCR 1.4.4, ONNX Runtime 1.23.2, isolated PostgreSQL and Chromium. Fourteen tests passed. They covered model execution, authorization of heatmap access, OCR mismatch, supervisor-only training, unchanged active weights, access controls, custody and storage regressions. The browser test exercised the expanded local dataset, mobile inspection, a heatmap, training and evaluation results. Docker image builds, live Supabase authentication, private archive uploads and Fabric commitments were not tested in this release. The archive backlog was not changed by this work.
