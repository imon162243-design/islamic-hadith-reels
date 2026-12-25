#!/usr/bin/env python3
"""
Solo House-Builder Reel Prompt Pool (Treehouse · Forest Cabin · Underground House)
Manages 36 curated start-to-finish construction episodes interleaved evenly across:
  1. Man building a house in a giant tree (tree)
  2. Man building a log/timber house in a deep forest (forest)
  3. Man digging and building an underground house by hand (underground)

Each episode includes:
  - A 4-stage timestamped 15s single-pass prompt for Gemini Omni 1.2 Flash (with native ASMR audio)
  - 3 sequential stage prompts for fal.ai Veo 3 Fast fallback
  - Custom 1080x1920 JPEG thumbnail copy & Instagram caption/hashtags
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "state" / "posted_houses.json"

BUILDER_STYLE = (
    "Ultra-realistic documentary bushcraft cinematography, shot on 35mm lens, natural overcast forest daylight "
    "transitioning into warm blue-hour twilight, authentic hand tools, wood shavings, dirt and sweat, "
    "consistent rugged solo craftsman in a rugged flannel shirt and canvas work boots across all shots, "
    "smooth cinematic time-lapse progression, zero text, zero watermarks."
)

AUDIO_STYLE_WOOD = (
    "Sound design: Crisp realistic bushcraft ASMR — rhythmic axe chops, handsaw cutting cedar, "
    "hammer driving nails into timber, rustling pine leaves, woodland birdsong, and gentle crackling hearth fire at dusk. "
    "No spoken dialogue, no background music."
)

AUDIO_STYLE_DIG = (
    "Sound design: Crisp realistic primitive-building ASMR — metal shovel slicing rich forest soil, "
    "pickaxe carving earth walls, heavy wooden logs thudding into place, pouring clay mortar, "
    "gentle evening rain on mossy turf, and crackling underground fireplace. No spoken dialogue, no background music."
)

# 12 distinct Treehouse construction episodes
TREE_BUILDS = [
    (
        "tree_build_01",
        "BUILDING A TREEHOUSE ALONE",
        "From Bare Pine Branches to Cozy Home",
        "giant ancient pine tree deep in a misty evergreen forest",
        "hoisting heavy cedar beams up a giant pine trunk with a hand rope pulley and securing a timber floor platform between thick branches",
        "fast time-lapse of the same man hammering wooden wall studs, fitting rustic timber siding and large glass window frames high in the canopy",
        "nailing layered cedar roof shingles, lashing a wooden rope bridge to the deck, and hanging warm brass lanterns as evening mist rolls in",
        "warm golden light glowing from inside the finished handcrafted two-story treehouse at dusk while the craftsman steps onto the wooden balcony with a steaming mug",
    ),
    (
        "tree_build_02",
        "REDWOOD SPIRAL TREEHOUSE BUILD",
        "Hand-Building Stairs & Cabin Up a Giant Tree",
        "towering mossy redwood tree in a quiet Pacific forest",
        "sawing thick timber treads and bolting a handcrafted spiral staircase step-by-step around the massive mossy redwood trunk",
        "carrying notched cedar logs up the spiral stairs and framing a hexagonal wooden house platform wrapped cleanly around the living tree",
        "raising steep A-frame rafters, nailing dark wooden roof boards, and fitting panoramic windows facing the misty treetops",
        "blue-hour reveal of the completed lantern-lit spiral staircase winding up to the glowing redwood treehouse while the builder lights a small wood stove inside",
    ),
    (
        "tree_build_03",
        "RAINPROOF GLASS TREEHOUSE BUILD",
        "Building a Cozy Loft 40 Feet Up",
        "tall twin spruce trees overlooking a misty mountain valley",
        "climbing with a harness to brace heavy crossbeams between twin spruce trunks and laying thick pine floorboards",
        "raising angled timber walls and carefully installing a huge slanted glass skylight roof directly beneath the swaying pine canopy",
        "sealing the cedar seams with hand tools, building a wooden loft bed frame, and mounting a cast-iron stove chimney pipe through the wall",
        "gentle evening rain begins falling on the glowing glass skylight while the builder relaxes warm and dry inside his finished treetop sanctuary",
    ),
    (
        "tree_build_04",
        "RIVERSIDE TREEHOUSE FROM SCRATCH",
        "Solo Build Above a Flowing Forest Creek",
        "massive crooked oak tree overhanging a rocky woodland stream",
        "hauling hand-hewn oak logs across mossy creek stones and hoisting them into the giant oak's fork to build a sturdy deck",
        "framing wooden walls around the thick spreading oak branches and nailing handcrafted horizontal plank siding with a hammer",
        "building a gabled cedar-shingle roof, crafting a wooden veranda railing, and stringing warm lanterns above the rushing water",
        "twilight wide shot of the finished riverside treehouse reflecting golden light in the forest creek as the craftsman lights the hearth inside",
    ),
    (
        "tree_build_05",
        "OFF-GRID BAMBOO & TIMBER TREEHOUSE",
        "100% Hand-Built High in the Canopy",
        "lush ancient banyan and rainforest canopy surrounded by morning mist",
        "lashing thick cured bamboo poles and hardwood support beams tightly with natural hemp rope to form an elevated tree platform",
        "weaving split-bamboo walls, framing arched open shutters, and raising a steep curved thatched roof frame above the branches",
        "tying dense layers of dried palm thatch onto the roof rafters and weaving a suspended bamboo entrance bridge",
        "golden dusk reveal of warm oil lamps glowing inside the finished handcrafted canopy treehouse as rain patters softly on the thatched roof",
    ),
    (
        "tree_build_06",
        "TWO-STORY FOREST TREEHOUSE BUILD",
        "Solo Craftsman Builds Double-Decker Home",
        "cluster of three towering Douglas fir trees in dense woodland",
        "anchoring massive steel-and-timber knee braces onto three fir trunks and nailing down the lower cedar deck floor",
        "erecting tall corner posts for a two-story timber frame, adding an interior wooden ladder and framing an upper sleeping loft",
        "attaching rough-cut bark-edge wood siding, installing multi-pane cabin windows, and capping both levels with cedar shingle roofs",
        "dusk cinematic pullback revealing both stories glowing warmly with amber firelight high in the firs while the craftsman leans on the upper rail",
    ),
    (
        "tree_build_07",
        "WINTER PINE TREEHOUSE BUILD",
        "Building a Warm Shelter High in Snowy Pines",
        "snow-dusted evergreen forest with tall pine trees under crisp winter air",
        "clearing snow off heavy pine boughs, cutting insulated timber floor joists, and laying a thick double-plank wooden deck",
        "building insulated log-and-plank walls, stuffing natural moss chinking between seams, and fitting double-glazed frosted windows",
        "framing a steep snow-shedding metal-and-wood roof and assembling a glowing black iron wood stove with chimney smoke rising",
        "blue-hour snow falling softly around the finished warm-lit winter treehouse as thick cozy smoke curls from the chimney",
    ),
    (
        "tree_build_08",
        "CLIFFSIDE CEDAR TREEHOUSE BUILD",
        "Suspended Over a Misty Forest Gorge",
        "gnarled ancient cedar tree perched beside a mossy mountain cliff edge",
        "anchoring heavy cantilever timber beams between the cliff rock and giant cedar trunk to form a dramatic cantilevered deck",
        "raising clean modern-rustic wood framing, nailing vertical charred-cedar boards, and sliding in floor-to-ceiling valley windows",
        "fastening a slanted overhang roof, building a cantilevered wooden porch railing, and installing warm outdoor eaves sconces",
        "sunset-to-dusk reveal of the glowing cliffside treehouse floating above the misty gorge while the builder watches the clouds roll below",
    ),
    (
        "tree_build_09",
        "A-FRAME TREEHOUSE IN THE CANOPY",
        "Steep Timber Triangle Built in the Trees",
        "huge mossy evergreen trees deep in an old-growth forest",
        "building a wide elevated cedar platform anchored securely to heavy tree trunks using hand saws and timber bolts",
        "raising dramatic triangular A-frame rafters by rope and hammering thick horizontal roof decking from platform to peak",
        "fitting a giant triangular glass front gable wall, hanging a rustic plank door, and fastening dark cedar shingles",
        "twilight reveal of the glowing triangular A-frame treehouse shining brightly among dark misty evergreens as the builder steps inside",
    ),
    (
        "tree_build_10",
        "AUTUMN OAK TREEHOUSE FROM SCRATCH",
        "Hand-Built Sanctuary in Golden Leaves",
        "massive ancient oak tree glowing with autumn gold and amber foliage",
        "carrying hand-milled oak planks through fallen leaves and hoisting floor beams up into the stout oak branches",
        "framing curved timber window bays around living oak limbs and hammering warm tongue-and-groove wood walls",
        "laying rustic wood-shake roofing, crafting a winding timber stairway, and setting up a cozy window bench inside",
        "warm dusk shot of golden lantern light beaming out through autumn leaves from the finished handcrafted oak treehouse",
    ),
    (
        "tree_build_11",
        "LAKESIDE WILLOW TREEHOUSE BUILD",
        "Solo Build Above Calm Forest Water",
        "giant weeping willow and pine trees along a glassy misty forest lake",
        "setting timber supports into the sturdy tree boughs overlooking the calm lake and nailing down a cedar deck",
        "raising timber wall frames, installing tall lakeside french windows, and nailing rustic clapboard siding",
        "securing a pitched cedar roof, adding a small hanging porch swing, and lighting warm glass lanterns",
        "twilight wide shot showing the finished glowing treehouse mirrored perfectly in the calm lake as the builder rests on the porch",
    ),
    (
        "tree_build_12",
        "SECRET CANOPY CABIN FROM SCRATCH",
        "Zero Machinery — 100% Hand-Built Treehouse",
        "secluded misty forest clearing centered on a massive ancient spruce",
        "peeling bark off fallen spruce poles with a drawknife and hauling beams up into the branches to build the subfloor",
        "notching interlocking round timber walls high in the tree and hammering hand-split cedar boards into place",
        "framing a mossy wood-shingle roof, crafting a sturdy wooden door with iron hinges, and lighting a crackling stove",
        "cinematic blue-hour reveal of the finished secret canopy cabin glowing warmly in the mist while the craftsman closes the wooden door",
    ),
]

# 12 distinct Forest Cabin construction episodes
FOREST_BUILDS = [
    (
        "forest_build_01",
        "BUILDING A FOREST LOG CABIN ALONE",
        "From Raw Trees to Warm Fireplace Home",
        "quiet mossy clearing beside a gentle woodland stream in deep pine forest",
        "felling and debarking straight pine logs with an axe and laying heavy river-stone foundation piers beside the stream",
        "fast time-lapse of the same craftsman saddle-notching round pine logs and stacking them higher course by course to build solid cabin walls",
        "hoisting heavy ridge beams, laying cedar roof shingles, stacking a river-stone chimney, and fitting warm glass windows",
        "blue-hour dusk reveal of the finished log cabin glowing with warm amber fireplace light and chimney smoke drifting into the misty pines",
    ),
    (
        "forest_build_02",
        "SOLO A-FRAME FOREST CABIN BUILD",
        "Hand-Building a Glass Timber Sanctuary",
        "secluded fern-carpeted evergreen valley surrounded by towering firs",
        "leveling mossy forest soil, setting timber pier blocks, and nailing together a solid elevated cedar floor deck",
        "raising giant triangular A-frame timber trusses one by one with ropes and fastening thick wood roof sheathing from ground to peak",
        "installing a towering triangular glass front wall, nailing dark standing-seam roof panels, and building a cozy loft bedroom inside",
        "twilight reveal of the finished A-frame cabin blazing with warm amber light inside the dark misty forest as the builder stokes the fireplace",
    ),
    (
        "forest_build_03",
        "STONE & TIMBER FOREST COTTAGE",
        "Hand-Built With River Rock & Cedar",
        "quiet mossy hollow deep in an ancient birch and pine forest",
        "gathering smooth river stones from a forest creek and mortaring thick stone foundation walls and a massive hearth fireplace",
        "setting rough-hewn cedar timber framing atop the stone base and filling walls with warm wood planks and rustic casement windows",
        "nailing steep hand-split wood roof shakes, crafting an arched oak front door, and laying a stone stepping-stone path",
        "dusk reveal of the finished fairy-tale stone-and-timber forest cottage glowing warmly with lantern light and crackling chimney smoke",
    ),
    (
        "forest_build_04",
        "BUSHCRAFT MOSS-ROOF CABIN BUILD",
        "100% Primitive Forest Shelter From Scratch",
        "deep misty old-growth pine forest floor covered in emerald moss",
        "clearing deadfall, digging post holes by hand, and setting stout peeled pine support posts tightly into the earth",
        "stacking horizontal log walls, packing soft green forest moss tightly between every log seam, and building a clay-and-stone fireplace",
        "laying closely spaced roof poles, covering them with waterproof birch bark and thick slabs of living emerald forest moss",
        "evening rain falling softly on the finished moss-roofed bushcraft cabin while warm firelight flickers brightly from its wooden doorway",
    ),
    (
        "forest_build_05",
        "LAKESIDE LOG HOUSE FROM SCRATCH",
        "Building a Cozy Cabin by the Water",
        "quiet misty shoreline of a remote pine-ringed mountain lake",
        "setting heavy cedar pilings along the mossy shore and nailing a wide wooden deck overhanging the calm water",
        "stacking interlocking hand-notched spruce logs, cutting out wide lakeside window openings with a chainsaw, and fitting timber frames",
        "raising exposed cathedral ceiling rafters, laying cedar roof boards, and hanging warm porch lanterns facing the lake",
        "twilight reflection shot of the completed glowing lakeside cabin mirroring golden light across the calm water while the builder sits by the fire",
    ),
    (
        "forest_build_06",
        "WINTER FOREST CABIN SOLO BUILD",
        "Building a Heated Refuge in Deep Snow",
        "snow-covered pine forest clearing with crisp winter mist",
        "shoveling deep snow down to frozen ground, setting stone footings, and framing a heavy insulated timber floor deck",
        "stacking thick notched spruce logs into sturdy cabin walls, sealing seams with wool chinking, and fitting triple-pane windows",
        "fastening a steep dark roof, installing a cast-iron wood stove with stovepipe, and stacking split firewood neatly on the porch",
        "blue-hour snow swirling gently around the completed warm glowing cabin while bright firelight shines onto the snow outside",
    ),
    (
        "forest_build_07",
        "CREEKSIDE TIMBER & GLASS CABIN",
        "Hand-Built Retreat Beside Flowing Water",
        "lush mossy ravine beside a bubbling mountain creek under tall evergreens",
        "building a sturdy stone-and-cedar footbridge over the creek and framing a raised timber floor platform along the mossy bank",
        "erecting clean dark-timber posts, nailing warm cedar interior paneling, and lifting massive glass sliding walls into place",
        "fastening an overhanging shed roof, building a sunken cedar porch deck, and lighting a stone fire pit beside the water",
        "dusk wide shot of the glowing modern-rustic forest cabin reflecting in the rushing creek as the craftsman brews tea inside",
    ),
    (
        "forest_build_08",
        "HAND-HEWN CEDAR CABIN IN WOODS",
        "Traditional Axe & Saw Forest Build",
        "sun-dappled clearing deep in an untouched cedar woodland",
        "squaring fallen cedar logs with a broadaxe and laying heavy notched sill beams over flat woodland boulders",
        "stacking hand-hewn square timber walls with dovetail corner joints and fitting rustic shuttered windows",
        "building a covered front porch with peeled log pillars, nailing hand-split shakes onto the roof, and assembling a stone chimney",
        "golden twilight shot of the finished traditional cedar cabin with soft woodsmoke rising and warm lantern light welcoming from the porch",
    ),
    (
        "forest_build_09",
        "RAINY WOODS TINY HOUSE BUILD",
        "Compact Off-Grid Cabin Built by Hand",
        "misty fern-filled rainforest clearing surrounded by towering evergreens",
        "framing a compact timber foundation platform on mossy stones and laying thick tongue-and-groove cedar flooring",
        "raising timber wall frames, nailing charred black-wood exterior siding, and installing a huge panoramic forest window",
        "building a slanted corrugated-and-cedar rain roof, crafting a cozy built-in bunk bed, and installing a tiny glowing wood stove",
        "steady forest rain glistening on the finished dark-wood tiny cabin as warm amber light pours out into the misty woods",
    ),
    (
        "forest_build_10",
        "BAMBOO & CLAY FOREST HOUSE BUILD",
        "Natural Earth & Timber Woodland Home",
        "lush green bamboo and evergreen forest clearing beside mossy rocks",
        "harvesting mature timber poles, setting stone footings, and framing a sturdy curved wooden house skeleton",
        "weaving bamboo wall lath, mixing natural clay plaster with straw, and hand-troweling smooth warm earthen walls",
        "thatching a thick overhanging roof, fitting handcrafted arched wood windows, and building an outdoor stone hearth",
        "warm dusk reveal of the finished natural clay-and-timber forest house glowing softly in the quiet twilight woods",
    ),
    (
        "forest_build_11",
        "DEEP WOODS FIREPLACE CABIN BUILD",
        "Built Around a Giant River-Stone Hearth",
        "secluded clearing under towering mossy hemlocks at morning mist",
        "building a monumental floor-to-ceiling river-stone fireplace and chimney first right in the center of the forest clearing",
        "framing a soaring timber-beam cabin directly around the stone hearth, nailing warm pine walls and tall gable glass",
        "laying heavy cedar roof planks, installing a rustic oak door, and lighting the very first roaring log fire in the stone hearth",
        "cozy blue-hour reveal through the tall glass windows showing the finished forest cabin blazing with warm firelight as mist settles outside",
    ),
    (
        "forest_build_12",
        "AUTUMN FOREST LOG RETREAT BUILD",
        "Solo Build Surrounded by Golden Woods",
        "peaceful forest clearing carpeted in golden autumn leaves and tall pines",
        "clearing fallen leaves, setting flat stone foundation piers, and hewing sturdy timber floor joists",
        "stacking warm golden pine logs into tight interlocking cabin walls and fitting handcrafted wood-framed windows",
        "raising exposed roof rafters, laying dark cedar shingles, building a rocking-chair porch, and firing up the wood stove",
        "golden dusk wide shot of the completed autumn forest cabin glowing warmly beneath amber trees with gentle chimney smoke rising",
    ),
]

# 12 distinct Underground House construction episodes
UNDERGROUND_BUILDS = [
    (
        "underground_build_01",
        "DIGGING AN UNDERGROUND HOUSE ALONE",
        "From Bare Forest Hill to Cozy Earth Home",
        "lush mossy green forest hillside surrounded by tall misty pines",
        "digging deep into the mossy hillside with a shovel and pickaxe, excavating a wide subterranean room and carving earthen steps",
        "fast time-lapse of the same craftsman setting sturdy cedar support arches, stacking stone retaining walls, and building an arched oak-and-glass doorway",
        "laying heavy timber roof beams over the dugout, covering them with waterproof clay and lush green moss turf, and building a stone hearth inside",
        "twilight reveal of the finished hidden underground hillside house glowing warmly through its arched glass doorway beneath the mossy forest slope",
    ),
    (
        "underground_build_02",
        "SECRET UNDERGROUND BUNKER HOUSE",
        "Hand-Dug Shelter With a Glass Skylight",
        "quiet flat fern meadow deep inside a misty evergreen forest",
        "marking a wide square on mossy forest soil and digging straight down with shovel and bucket hoist to carve a deep earth chamber",
        "reinforcing the excavated clay walls with vertical cedar planks, carving built-in earthen benches, and framing heavy overhead log ceiling beams",
        "installing a large round glass oculus skylight in the roof, piling earth and green moss back over the top, and building a hidden hatch stairway",
        "dusk reveal showing warm golden firelight glowing up through the circular skylight in the forest floor while the builder relaxes warmly underground",
    ),
    (
        "underground_build_03",
        "HOBBIT EARTH HOUSE FROM SCRATCH",
        "Building a Round-Door Hillside Home",
        "rolling emerald-green grassy hillside bordered by mossy stones and pines",
        "excavating an arched alcove deep into the grassy hill with hand tools and laying curved fieldstone retaining walls along the path",
        "building curved laminated timber ceiling ribs inside the hillside and crafting an iconic circular solid-oak door and round hobbit windows",
        "plastering the cozy interior walls in warm natural clay, rolling living green sod over the curved roof, and lighting a brick hearth",
        "golden dusk shot of the finished round-door underground hobbit home glowing warmly beneath wildflowers and green grass",
    ),
    (
        "underground_build_04",
        "UNDERGROUND STONE & TIMBER HOME",
        "Carved Deep Into a Forest Slope",
        "steep mossy woodland bank beside tall cedars and wet granite boulders",
        "digging out a spacious cavern into the hillside slope and hauling flat forest stones to build thick dry-stone interior walls",
        "hewing thick cedar crossbeams, setting them atop the stone walls, and crafting a recessed stone fireplace with an underground chimney flue",
        "covering the timber roof in layers of clay, gravel, and thick mossy forest turf, then fitting a warm multi-pane timber glass front",
        "blue-hour reveal of the finished stone-and-timber underground home blending invisibly into the forest hill with warm amber glow pouring out",
    ),
    (
        "underground_build_05",
        "SOLO DUGOUT CABIN IN THE WOODS",
        "100% Primitive Underground Shelter Build",
        "deep pine forest floor beneath ancient mossy evergreens",
        "digging a deep rectangular pit-house foundation into rich forest soil and carving neat earthen entry stairs down into the shelter",
        "lining the dirt walls with peeled pine logs, raising a low pitched timber roof frame, and crafting a clay-and-rock corner hearth",
        "layering thick pine boughs, waterproof bark, and lush forest earth over the roof until the shelter disappears into the woodland floor",
        "evening rain falling outside while bright crackling firelight glows warmly from the sunken timber doorway of the finished dugout cabin",
    ),
    (
        "underground_build_06",
        "UNDERGROUND COURTYARD HOUSE BUILD",
        "Hidden Sunken Sanctuary Under a Meadow",
        "secluded misty forest clearing with lush ferns and soft woodland soil",
        "excavating a wide sunken central courtyard pit and digging living alcoves outward beneath the surrounding mossy earth",
        "building smooth stone-and-timber walls around the sunken atrium, installing tall glass courtyard doors, and placing stepping stones over a small rain pool",
        "covering the surrounding living quarters with heavy timber beams and lush green grass roofs while leaving the tranquil central garden open to sky",
        "twilight reveal looking down into the glowing hidden underground courtyard house surrounded by dark misty forest",
    ),
    (
        "underground_build_07",
        "UNDERGROUND FIREPLACE SANCTUARY",
        "Building a Warm Winter Earth Shelter",
        "snow-dusted evergreen hillside in crisp quiet winter forest",
        "digging through frosty soil into the sheltered hillside bank and excavating a snug vaulted subterranean living space",
        "building an arched river-stone fireplace with an earth-insulated chimney and lining the cozy walls with warm aromatic cedar boards",
        "framing heavy log rafters, insulating the roof under thick packed earth and snow, and fitting a sturdy insulated plank door with glowing window",
        "twilight snow falling outside while warm amber light and steady chimney smoke rise from the cozy finished underground winter shelter",
    ),
    (
        "underground_build_08",
        "CREEKSIDE UNDERGROUND EARTH HOME",
        "Hidden Shelter Dug Beside a Forest Stream",
        "mossy sloped bank right beside a clear rocky woodland creek",
        "excavating a curved chamber into the mossy creek bank and building a stone floodwall and stepping-stone entryway along the water",
        "setting arched cedar beams inside the dug chamber, mortaring smooth creek-stone walls, and framing a wide glass window facing the stream",
        "replanting native ferns and moss across the earth roof and installing warm hanging brass lanterns along the stone entry",
        "dusk reveal of the finished underground creekside home glowing warmly beside the rushing water beneath a blanket of mossy ferns",
    ),
    (
        "underground_build_09",
        "UNDERGROUND BRICK-HEARTH HOUSE",
        "Hand-Dug Clay, Stone & Timber Earth Home",
        "quiet red-clay forest hillside surrounded by towering pines",
        "carving a deep domed room into the firm hillside clay using pickaxe and spade, shaping built-in shelving niches directly into the earth",
        "laying warm handmade clay bricks for an arched doorway and cozy hearth oven, then framing heavy timber roof joists",
        "smoothing natural lime-clay plaster across the vaulted walls, sealing the earth roof with living green grass, and lighting the clay hearth",
        "warm dusk shot of firelight flickering inside the finished handcrafted clay-and-timber underground home tucked inside the pine hill",
    ),
    (
        "underground_build_10",
        "UNDERGROUND SPIRAL-ENTRY SHELTER",
        "Hidden Woodland Entrance to Cozy Home",
        "ancient mossy pine forest floor with soft ferns and granite rocks",
        "digging a curving stone-lined staircase spiraling gently down beneath the forest floor into a hidden vaulted underground chamber",
        "building thick timber ribs and warm plank flooring underground, installing a sunken fire pit and cozy curved bench seating",
        "capping the chamber with a sturdy log-and-earth roof plus a clear circular rain-proof skylight hidden among ferns",
        "blue-hour reveal descending the lantern-lit stone steps into the warm glowing underground sanctuary while rain falls softly overhead",
    ),
    (
        "underground_build_11",
        "TURF-ROOF HILLSIDE EARTH HOUSE",
        "Nordic-Style Underground Home Built Solo",
        "misty green mountain valley slope surrounded by wild grass and pines",
        "digging back into the grassy slope, laying a thick fieldstone base, and framing a traditional heavy timber ridge-and-post structure",
        "closing the front gable in warm vertical timber planks with cozy glowing windows and insulating the earth-bermed side walls",
        "rolling thick slabs of living emerald grass turf across the entire pitched roof and crafting a stone chimney",
        "dusk wide shot of the completed Nordic turf-roof earth house nestled seamlessly into the misty mountain hillside with glowing windows",
    ),
    (
        "underground_build_12",
        "RAINY FOREST UNDERGROUND LODGE",
        "Cozy Subterranean Home Built by Hand",
        "deep mossy evergreen slope under soft misty forest skies",
        "excavating a wide terraced opening into the forest hill, setting boulder retaining walls and sturdy cedar foundation beams",
        "raising vaulted timber arches, nailing warm cedar tongue-and-groove ceiling boards, and sliding in tall rain-proof glass doors",
        "covering the roof in deep forest soil, ferns, and moss, then building a glowing hearth fire and hanging amber entry lanterns",
        "cinematic twilight reveal as gentle rain falls over the lush mossy hillside while the finished underground lodge glows warmly inside",
    ),
]

CATEGORY_HASHTAGS = {
    "tree": "#TreehouseBuild #BuildingATreehouse #SoloBuilder #Bushcraft #PrimitiveBuilding #Treehouse #OffGridLiving #Woodworking #CabinBuild #NatureBuilder #CozyShelter #TimeLapseBuild",
    "forest": "#LogCabinBuild #BuildingACabin #SoloBuilder #Bushcraft #ForestCabin #CabinInTheWoods #OffGridLiving #Woodworking #HandBuilt #PrimitiveTechnology #CozyCabin #TimeLapseBuild",
    "underground": "#UndergroundHouse #EarthHouse #SoloBuilder #Bushcraft #PrimitiveBuilding #UndergroundShelter #DugoutCabin #OffGridLiving #HobbitHouse #SurvivalShelter #HandBuilt #TimeLapseBuild",
}

CATEGORY_BADGE = {
    "tree": "SOLO TREEHOUSE BUILD",
    "forest": "SOLO FOREST CABIN BUILD",
    "underground": "SOLO UNDERGROUND BUILD",
}


def _make_episode(category: str, row: tuple) -> dict:
    key, cover_title, cover_subtitle, location, s1, s2, s3, s4 = row
    audio_style = AUDIO_STYLE_DIG if category == "underground" else AUDIO_STYLE_WOOD
    badge = CATEGORY_BADGE[category]

    # 15-second continuous 4-beat timestamped prompt for Gemini Omni 1.2 Flash
    omni_prompt = (
        f"A fast-paced cinematic 15-second start-to-finish solo construction video of one rugged craftsman "
        f"building an entire house by hand at a {location}. {BUILDER_STYLE}\n"
        f"[0-4s] Beginning of the build: the craftsman is {s1}.\n"
        f"[4-8s] Mid-build progression: {s2}.\n"
        f"[8-12s] Finishing the structure: the same craftsman is {s3}.\n"
        f"[12-15s] Completed house reveal: {s4}.\n"
        f"{audio_style}"
    )

    # 3 sequential 6-second stage prompts for fal.ai Veo 3 Fast fallback
    fal_stage_prompts = [
        f"Vertical 9:16 documentary bushcraft video at a {location}. {BUILDER_STYLE} Stage 1: A solo rugged craftsman in flannel is {s1}. {audio_style}",
        f"Vertical 9:16 documentary bushcraft time-lapse at the same {location}. {BUILDER_STYLE} Stage 2: {s2}, then {s3}. {audio_style}",
        f"Vertical 9:16 cinematic dusk reveal at the same {location}. {BUILDER_STYLE} Final reveal: {s4}. {audio_style}",
    ]

    return {
        "id": f"build:{key}",
        "slug": key,
        "category": category,
        "badge": badge,
        "cover_title": cover_title,
        "cover_subtitle": cover_subtitle,
        "location": location,
        "omni_prompt": omni_prompt,
        "fal_stage_prompts": fal_stage_prompts,
        "caption_hook": f"Watching one man build an entire {category} house from scratch 🔨🌲",
        "hashtags": CATEGORY_HASHTAGS[category],
    }


def load_posted_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"posted": []}


def save_posted_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_interleaved_catalog() -> list[dict]:
    """Interleave Treehouse Build -> Forest Cabin Build -> Underground House Build evenly across 36 episodes."""
    catalog = []
    max_len = max(len(TREE_BUILDS), len(FOREST_BUILDS), len(UNDERGROUND_BUILDS))
    for i in range(max_len):
        for cat, rows in (
            ("tree", TREE_BUILDS),
            ("forest", FOREST_BUILDS),
            ("underground", UNDERGROUND_BUILDS),
        ):
            if i < len(rows):
                catalog.append(_make_episode(cat, rows[i]))
    return catalog


def pick_next_episode(posted_ids: set[str], total_posted: int = 0) -> dict:
    catalog = build_interleaved_catalog()
    for ep in catalog:
        if ep["id"] not in posted_ids:
            return ep

    # Cycle 2+: fresh build iteration tag so automation never runs dry
    cycle_num = (total_posted // len(catalog)) + 1
    base = dict(catalog[total_posted % len(catalog)])
    base["id"] = f"{base['id']}:c{cycle_num}"
    base["slug"] = f"{base['slug']}_c{cycle_num}"
    return base


if __name__ == "__main__":
    cat = build_interleaved_catalog()
    print(f"Total solo house-building episodes: {len(cat)}")
    for ep in cat[:6]:
        print(f"  {ep['id']} [{ep['category']}] -> {ep['cover_title']}")
