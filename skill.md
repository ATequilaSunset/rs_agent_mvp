# Local remote-sensing perception tools

These tools inspect the input image using local checkpoints. `hbb_detect` uses
LAE-DINO in a separate Python environment; `obb_detect` uses YOLO, and the
configured `segment_objects` backend uses native SAM3 in a separate worker
process using the same `rs_agent` Python environment as the main pipeline.
Legacy configurations without a segmentation backend retain YOLO segmentation.
The planner must call a real tool and use its observations before producing the
scene graph. Ground-truth annotations are reserved for evaluation and must never
be supplied as perception results. The final deliverable is the scene graph in
the project's established `output/full.jsonl` message format by default; answering the
original question is outside this phase.

When the runtime explicitly selects `spatial_v2`, Python exports a versioned
graph with extensible node `attributes` and relation objects. All detections from
the latest successful observation of each called tool are retained, including
unrelated categories. Same-category detections are associated one-to-one by
bbox IoU; unmatched observations retain their own nodes and missing attributes.
HBB alone supplies bbox/center measurements for position and distance tasks;
the new directional edges strictly compare centers, not reference-box boundaries.
When multiple tools measure one node, the displayed bbox prioritizes the mask
extent, then OBB envelope, then HBB. All measurement sources are preserved. OBB nodes carry the
undirected major-axis angle and axis reliability; edges carry numeric pairwise
axis angle differences in `[0,90]`, never parallel/perpendicular judgement labels.
Those judgements belong to the downstream LLM. When the runtime sets
`min_axis_aspect_ratio: 0`, every geometrically valid OBB supplies its
longest-edge axis, including near-square boxes; the raw tool ambiguity flag
is retained for provenance but does not exclude the axis. A positive threshold
can still mark near-square axes ambiguous. HBB/Segment alone have no measured axis.

For an area, object-size comparison/ranking, or footprint-topology question,
the planner must call `hbb_detect` first and then
`segment_objects` on the same image. Both calls count against the tool budget;
the current spatial profile allows three calls so that OBB can also be explicitly
called for questions combining area and undirected orientation. Python recounts each saved original-resolution binary mask,
preserving holes without completing occluded surfaces. Node `attributes` include
`area_px2`, `area_unit: pixel^2`, `mask_path` and `mask_sha256`; bbox and its
midpoint come from the mask foreground's exclusive-max extents. Every unequal
pair of measured objects receives `area_greater_than` and its inverse
`area_less_than`, including cross-category pairs. Equal areas generate no edge;
edges contain neither differences nor ratios. Missing area is unknown, never
box area or zero. Mask nodes have no assumed OBB axis; matched OBB measurements
may supply one. Pairs of independent masks yield exact intersection pixel counts,
IoU, directional coverage (intersection/source area), and pixel-set
containment, disjointness and partial overlap. Bridge spanning requires a
reliable OBB axis plus bridge/corridor masks, not overlap alone. Unsupported region
categories and unknown mask completeness remain limitations. Do not fabricate missing
evidence or exceed the runtime budget. An HBB-only or OBB-only question may use one call.

When a text-promptable segmentation backend is configured, request category
concepts and retain all matching instances. Do not put upper/lower, nearest,
largest or other answer-selection conditions into the segmentation prompt.
This limits the prompt arguments, not the decision to use segmentation:
the largest/smallest object still requires instance masks for size measurement.
Accepted arguments and backend availability come from actual capabilities.
For SAM3, first explicitly call HBB, then pass `categories`; English noun prompts
come from the versioned runtime mapping. The executor automatically binds ALL
matching-category boxes from the latest successful HBB call on the same unchanged
image. It reads the full saved observation, not the rounded top-eight summary.
The Planner must pass only `categories`; never provide `box_prompts`, coordinates
or source IDs. If the Planner supplies redundant box_prompts, the executor
ignores and records them, then independently binds the complete real HBB set.
Execution-side coordinates, categories and IDs must exactly match the source;
subsets and top-k remain rejected.
Every requested category must have HBB boxes. Missing or stale HBB, changed images,
empty category results and invented boxes prevent segmentation from starting;
there is no text-only fallback. The executor does not silently call HBB for you.
The runtime normalizes boxes to cxcywh and combines all positive boxes with the text before
one grounding pass per category. Positive boxes are model guidance, not a mask
crop or a rule that silently removes output instances outside those boxes.
Confidence/mask thresholds, resolution and seed are globally fixed. Do not pass
`conf`, `imgsz`, `texts`, `max_det`, paths or device to SAM3.

## Shared contract

- Read the runtime's `capabilities()` report first. For YOLO it inspects the
  actual checkpoint class tables on CPU. For LAE-DINO it reports open-vocabulary
  support, required categories, and a versioned catalog of known canonical aliases
  (not a category allowlist). Each observation records its own request label order.
  The report includes backend,
  task, raw names, canonical categories, model path/hash and per-tool arguments.
  LAE-DINO's open vocabulary does not certify detection accuracy or completeness.
  New HBB categories do not extend the independent OBB/SAM3 category lists.
- All tools accept finite `conf` in `[0,1]` and integer `max_det`.
  This paragraph applies to HBB and YOLO tools only. The SAM3 Planner accepts
  only categories; the executor binds source-verified box_prompts after HBB,
  with globally fixed thresholds.
  HBB defaults to `conf=0.2`, `max_det=300`, with `max_det` in `[1,300]`.
  HBB additionally REQUIRES a nonempty `categories` list on every call. Its
  preprocessing is fixed by its model configuration; do not send `imgsz`, `texts`,
  or class-ID filters. Missing categories are rejected before model execution.
  OBB and legacy YOLO Segment default to `conf=0.25`, `max_det=300`, with `max_det` in
  `[1,1000]`; they also accept `imgsz`, a multiple of 32 in `[32,2048]`.
  The runtime supplies image, device, weights and artifact directory; the Planner
  supplies the HBB request vocabulary through categories.
- Every successful observation contains the tool name, `status: ok`, original
  image dimensions, model provenance, raw class names, supported categories,
  detections, warnings and elapsed seconds. A detection preserves its `source_id`,
  raw class ID/name, canonical category, confidence, and pixel-coordinate HBB.
  Image coordinates use the upper-left origin, with x rightwards and y downwards.
- `car`, `bus`, `truck`, `large-vehicle`, and `small-vehicle` map to the broad
  `vehicle` category. `boat` maps to `ship`, `plane` to `airplane`,
  `storage-tank` to `storagetank`, and `baseball-diamond` to `baseballfield`.
  Known court/track labels retain their corresponding DIOR category. DOTA's
  `helicopter` and `roundabout` remain explicit additional categories.
  Novel HBB phrases use a lowercase underscore-separated category, e.g.
  `parking lot` becomes `parking_lot`; raw class names are retained unchanged
  after whitespace/case normalization. Unrecognized YOLO classes still use
  `unmapped:<original class name>` and must not be discarded.
  In particular, `soccer-ball-field` is not a golf course, and `swimming-pool`
  has no trusted DIOR mapping.
- Zero detections mean this invocation found no objects at its configured
  threshold. They do not prove that the image contains no objects or that an
  unsupported class is absent. Tool errors propagate to the runtime and must be
  recorded as failures, never represented as successful observations.
- Select follow-up tools from the question, known class coverage and prior
  observations. Respect the runtime's round and retry limits. Repeated calls
  require a concrete reason such as obtaining orientation, mask geometry or a
  lower-threshold follow-up. The graph includes all retained observations after
  deterministic cross-tool matching; the question must not silently erase
  candidates within the selected target and reference categories. Scope may
  filter categories, but must not filter candidates by direction, distance or
  top-k. Complete observations remain saved, including out-of-scope detections.
- Python geometry computes coordinates, sizes, distances and geometric
  relations. The LLM must not invent numerical attributes. A rotated box gives
  a long-axis orientation modulo 180 degrees; it does not identify head/tail,
  travel direction or semantic `same_heading` / `different_heading`. Mask or box
  containment does not establish semantic membership or real-world connectivity.
  In spatial_v2, however, geometric footprint inclusion (all foreground pixels
  inside another mask), intersection, partial overlap and disjointness are
  supported measurements and require masks of both operands.

## Tool: hbb_detect

**name:** `hbb_detect`

**description:** Open-vocabulary object detection with the local LAE-DINO Swin-T LAE-1M checkpoint
and return horizontal boxes and confidence scores in original-image pixels.
The runtime uses its own LAE Python environment and local BERT weights.

**vocabulary:** The Planner must supply `categories` for EACH call. The runtime
passes exactly these ordered English names to the model with `custom_entities=True`,
without adding unrelated catalog categories or substituting a full vocabulary.
New English category concepts such as `parking lot` and `swimming pool` are allowed.
The configured versioned catalog supplies known canonical aliases; it is not an
allowlist. The DIOR20 base includes
airplane, airport, groundtrackfield, harbor, baseballfield, overpass,
basketballcourt, ship, bridge, stadium, storagetank, tenniscourt,
expressway service area, trainstation, expressway toll station, vehicle,
golffield, windmill, chimney and dam. A returned raw label ID refers to the
exact order in this invocation's requested categories, not a catalog or YOLO class ID. The adapter
maps labels to canonical categories, including `expressway-service-area` and
`expressway-toll-station`. Do not pass the question's spatial or ranking
conditions as a detection prompt. Request all target AND reference categories
needed by the question, but no unrelated categories. Each new HBB call replaces
the previous HBB observation, so repeated calls must include all still-needed
HBB categories. The model remains loaded when categories change between calls.

**arguments:** Required `categories`: a nonempty list of 1-64 unique English
category names/noun phrases, each 1-80 characters. Optional `conf` (default `0.2`)
and `max_det` (default `300`, range
`[1,300]`). The adapter explicitly retains raw scores strictly greater than
`conf`, then caps detections in descending score order. MMDetection's visualization
threshold alone does not filter returned raw predictions. Preprocessing follows
the model-config resize pipeline, normally `FixScaleResize` with `(800,1333)`
and preserved aspect ratio. All returned boxes refer to the original image.
For a two-storage-tank distance question, call
`{"action":"call_tool","name":"hbb_detect","arguments":{"categories":["storage tank"],"conf":0.2,"max_det":300}}`.
For a vehicle-to-tank question, request `["vehicle","storage tank"]`.
The worker rejects a vocabulary exceeding its text encoder's token budget;
it never silently truncates requested concepts.

**when to use:** Use for question-conditioned object detection, including novel
English category concepts, and for centers, horizontal bounding-box coordinates and
dimensions, counting or relative-position geometry. Bounding-box dimensions
are not object footprint sizes: never use HBB/OBB box area to rank objects as
largest/smallest unless the question explicitly requests box area. HBB cannot
measure reliable rotated long axes or complete-footprint containment. It is
also the mandatory first step before SAM3 segmentation.

**plan:**

1. Reason from the question about required target/reference concepts and measurements;
   select HBB if horizontal detection supplies the needed evidence. Check the
   independent class/measurement limits before also requesting OBB or SAM3.
2. Fill the required `categories` with the needed English category concepts;
   optionally set confidence and detection cap. The runtime binds model/image paths.
3. Read every retained detection. Preserve raw label IDs/names, confidence and
   source IDs. The runtime saves raw predictions, exact text prompt, vocabulary
   version/hash, model/config hashes and worker environment for audit.
4. Pass observations to Python geometry and cross-tool matching. If rotated
   geometry or mask detail is still required, request the appropriate next tool.
5. Record missing or unsupported attributes as unknown and retain the full
   observation in the trace.

## Tool: obb_detect

**name:** `obb_detect`

**description:** Detect oriented objects with local `yolo26x-obb.pt`. Default
`imgsz` is `1024`. Return the original-image four corners as `obb_corners`, an
enclosing HBB, major/minor axis lengths, and `axis_orientation_deg` in `[0,180)`.
The angle follows the longest rectangle edge, increasing from positive x toward
positive y. Near-square boxes carry a raw diagnostic ambiguity flag; under
the current spatial policy (aspect-ratio threshold 0), that flag does not
prevent using the measured OBB axis.
Standard official weights cover DOTA classes; inspect the actual class table.

**when to use:** Use for aerial objects covered by the checkpoint, or when
rotated extent, object-axis alignment or dense rotated-object localization is
needed. Use its supported categories rather than assuming coverage of all DIOR
classes.

**plan:**

1. Check the oriented checkpoint's actual class table.
2. Call `obb_detect` on the original image with validated parameters.
3. Preserve raw classes and four corners. Use the longest edge to obtain the
   undirected axis angle, correcting the possible short-axis convention.
4. Match observations to earlier detections using category compatibility and
   geometry. Preserve source references and unmatched objects.
5. Compute justified geometric relations in Python. Keep head/tail and semantic
   heading unknown; do not convert axis agreement into a heading annotation.

## Tool: segment_objects

**name:** `segment_objects`

**description:** With `backend: sam3`, segment the requested category concepts
using local `/data/lz/models/sam3/sam3.pt` in the configured `rs_agent` Python
environment. This tool requires a preceding successful `hbb_detect` call on the
same unchanged image. After HBB, the complete Planner action is
`{"action":"call_tool","name":"segment_objects","arguments":{"categories":["storagetank"]}}`
for storage tanks. Do not put the tool name in the `action` field; `action` must
be `call_tool` and the tool name belongs in `name`. The executor adds all matching
HBB boxes as mandatory positive guidance before invoking SAM3.
The runtime maps canonical categories to noun phrases, for example `storage tank`,
and returns all retained matching instances. Do not prompt for upper/lower,
largest/smallest or other answer conditions. Confidence and mask thresholds are
fixed globally at 0.5, internal resolution at 1008 and seed at 0 by current configs;
read actual capabilities for the run's fixed values. Each requested concept is
processed in this single tool call, with no automatic redetection or retuning.

Return instance detections plus original-resolution binary masks,
visible mask area in pixels, and external contours. Each `mask_path` points to
a compressed NPZ artifact whose `mask` array is `uint8`, shape `(height,width)`,
with foreground `1` and background `0`; SAM3 also saves one binary PNG per instance.
Legacy YOLO segmentation uses `yolo26x-seg.pt`, `imgsz=800` and COCO classes,
without category-prompt arguments. Contours are provided by the YOLO backend;
SAM3 guarantees masks, boxes, scores and foreground area.

**when to use (required measurement, not keyword-only matching):**

- Visible object area, size comparison or ranking, shape and contour. A question
  about the largest, smallest, bigger, smaller or equal-sized object (最大、最小、
  较大、较小、大小相同) requires foreground area even when the word “面积” is absent.
  Segment every candidate of the relevant class; bounding-box area is not a substitute.
- Geometric topology of complete footprints: contains/inside, intersects/overlaps,
  disjoint/outside, intersection or coverage ratio (包含、完全/完整位于某区域内、
  位于区域之外、相交、部分重叠、相离、交集面积、重叠率). Request masks for BOTH
  target objects and compared region/object categories; HBB coordinates alone
  cannot prove these relations. Treat these footprint predicates as constraints
  even when the final answer is a count, location, nearest/farthest object or
  center distance. For example, locating the nearest object among those fully
  within a region still requires object and region masks.
- Distinguish object size from coordinate/distance extrema: “最左/最右/最上/最下”,
  “最近/最远”, the maximum/minimum distance and pure counting are not size
  questions and do not by themselves require masks.
- This tool measures visible pixel footprints rather than semantic membership,
  inaccessible surfaces or real-world physical connectivity.

**Before finish:** If the question has a supported object-size or footprint-
topology condition, a successful HBB call alone is NOT sufficient. Call HBB
then Segment with every category whose mask is required, preserving all
candidates. If masks are unavailable after attempting the required tool, report
the missing evidence instead of substituting box geometry.

**plan:**

1. Check the segmentation and HBB capabilities for all target/reference categories.
2. Explicitly call `hbb_detect` on the original image. If any requested category
   has no returned boxes, record insufficient evidence and stop this segmentation
   path; do not fall back to text-only SAM3 or retune thresholds.
3. Call `segment_objects` with the requested categories. The executor binds every
   matching HBB box, validates source/image provenance, and saves both the original
   Planner action and the resolved arguments. Never choose boxes by upper/lower,
   size, distance or top-k. HBB and Segment are two separate Planner tool actions.
   SAM3 restores probabilities to original dimensions before thresholding;
   YOLO requests original-resolution masks through `retina_masks`.
4. Verify mask dimensions equal the original image dimensions. The runtime
   removes letterboxing when necessary, saves binary masks under the artifact
   directory, computes visible areas and extracts contours.
5. Preserve every returned instance, mask path, area and source reference.
   In spatial_v2, masks provide graph measurements; HBB supplies model guidance
   and position measurements, and matched OBB contributes actual axis attributes.
   No output filtering by the prompt boxes, and unmatched detections remain.
6. Compute only justified pixel geometry. Keep semantic `inside` (as opposed
   to observed mask-set containment), unseen area,
   physical size without scale, and head/tail direction unknown. Save all
   observations and artifact references in the execution trace.

Implementation API references: [Ultralytics prediction results](https://docs.ultralytics.com/modes/predict/),
[oriented boxes](https://docs.ultralytics.com/tasks/obb/), and
[instance segmentation](https://docs.ultralytics.com/tasks/segment/).
