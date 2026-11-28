# Local remote-sensing perception tools

These tools inspect the input image using local checkpoints. `hbb_detect` uses
LAE-DINO in a separate Python environment; `obb_detect` and `segment_objects`
use YOLO checkpoints in the agent environment.
The planner must call a real tool and use its observations before producing the
scene graph. Ground-truth annotations are reserved for evaluation and must never
be supplied as perception results. The final deliverable is the scene graph in
the project's established `output/full.jsonl` message format by default; answering the
original question is outside this phase.

When the runtime explicitly selects `spatial_v2`, Python exports a versioned
graph with extensible node `attributes` and relation objects. All detections from
the latest OBB observation are retained, including unrelated categories. This
profile does not merge HBB or segmentation measurements. Nodes carry the OBB,
undirected major-axis angle and axis reliability; edges carry numeric pairwise
axis angle differences in `[0,90]`, never parallel/perpendicular judgement
labels. Those judgements belong to the downstream LLM. Near-square object axes
are marked ambiguous under the configured aspect-ratio policy. Do not fabricate
missing evidence or repeat detection when the runtime supplies a one-call budget.

## Shared contract

- Read the runtime's `capabilities()` report first. For YOLO it inspects the
  actual checkpoint class tables on CPU. For LAE-DINO it reports the configured,
  versioned request vocabulary and its label order. The report includes backend,
  task, raw names, canonical categories, model path/hash and per-tool arguments.
  LAE-DINO's configured vocabulary does not certify detection accuracy or
  completeness. Categories outside the configured tools remain unknown.
- All tools accept finite `conf` in `[0,1]` and integer `max_det`.
  HBB defaults to `conf=0.2`, `max_det=300`, with `max_det` in `[1,300]`.
  HBB only accepts these two arguments. Its preprocessing is fixed by its model
  configuration; do not send `imgsz`, `texts`, `categories`, or class-ID filters.
  OBB and Segment default to `conf=0.25`, `max_det=300`, with `max_det` in
  `[1,1000]`; they also accept `imgsz`, a multiple of 32 in `[32,2048]`.
  The runtime supplies image, device, weights, vocabulary and artifact directory.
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
  Other classes use `unmapped:<original class name>` and must not be discarded.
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
  containment does not establish semantic `inside`. Leave these unsupported
  attributes/relations unknown according to the graph schema.

## Tool: hbb_detect

**name:** `hbb_detect`

**description:** Detect objects with the local LAE-DINO Swin-T LAE-1M checkpoint
and return horizontal boxes and confidence scores in original-image pixels.
The runtime uses its own LAE Python environment and local BERT weights.

**vocabulary:** The runtime supplies the fixed `dior20_v1` vocabulary from
`configs/lae_dino_dior20.json`, using `custom_entities=True`. It includes
airplane, airport, groundtrackfield, harbor, baseballfield, overpass,
basketballcourt, ship, bridge, stadium, storagetank, tenniscourt,
expressway service area, trainstation, expressway toll station, vehicle,
golffield, windmill, chimney and dam. A returned raw label ID refers to the
exact order in this invocation's vocabulary, not a YOLO class ID. The adapter
maps labels to canonical categories, including `expressway-service-area` and
`expressway-toll-station`. Do not pass the question's spatial or ranking
conditions as a detection prompt. All configured categories are requested.

**arguments:** `conf` (default `0.2`) and `max_det` (default `300`, range
`[1,300]`). The adapter explicitly retains raw scores strictly greater than
`conf`, then caps detections in descending score order. MMDetection's visualization
threshold alone does not filter returned raw predictions. Preprocessing follows
the model-config resize pipeline, normally `FixScaleResize` with `(800,1333)`
and preserved aspect ratio. All returned boxes refer to the original image.

**when to use:** Use for an initial object inventory when its configured vocabulary covers
the relevant objects, and for centers, horizontal bounding-box extents, sizes,
counting or relative-position geometry. It cannot measure a reliable rotated
long axis.

**plan:**

1. Check the configured vocabulary and capabilities, including target and
   reference categories. The runtime binds all model and image paths.
2. Call `hbb_detect` with confidence and detection cap only.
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
positive y. Near-square boxes are flagged as having an ambiguous long axis.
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

**description:** Segment instances with local `yolo26x-seg.pt`. Default `imgsz`
is `800`. Return instance detections plus original-resolution binary masks,
visible mask area in pixels, and external contours. Each `mask_path` points to
a compressed NPZ artifact whose `mask` array is `uint8`, shape `(height,width)`,
with foreground `1` and background `0`. Standard official weights cover COCO
classes; they cannot segment arbitrary semantic classes from text prompts.

**when to use:** Use when supported objects require visible area, shape, contour
or pixel-overlap information beyond a box. It is an instance segmentation tool;
it does not recover unobserved object surfaces or semantic containment.

**plan:**

1. Check the segmentation checkpoint's supported categories and prior detections.
2. Call `segment_objects`; request original-resolution masks internally through
   the runtime's `retina_masks` setting.
3. Verify mask dimensions equal the original image dimensions. The runtime
   removes letterboxing when necessary, saves binary masks under the artifact
   directory, computes visible areas and extracts contours.
4. Match each instance to existing object nodes using category and geometry;
   preserve mask paths, area, contours and source references.
5. Compute only justified pixel geometry. Keep semantic `inside`, unseen area,
   physical size without scale, and head/tail direction unknown. Save all
   observations and artifact references in the execution trace.

Implementation API references: [Ultralytics prediction results](https://docs.ultralytics.com/modes/predict/),
[oriented boxes](https://docs.ultralytics.com/tasks/obb/), and
[instance segmentation](https://docs.ultralytics.com/tasks/segment/).
