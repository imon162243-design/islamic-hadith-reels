#!/usr/bin/env python3
"""
Cozy Living House Tour Pool Manager (Treehouse · Forest Cabin · Underground Home)
Manages 36 curated multi-scene architectural tour episodes interleaved evenly across:
  1. Treehouses
  2. Forest Cabins
  3. Underground Earth Homes
Persists upload history in state/posted_houses.json so consecutive uploads always rotate
habitats and never repeat back-to-back.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HOUSES_DIR = BASE_DIR / "assets" / "houses"
AUDIO_DIR = BASE_DIR / "assets" / "house_audio"
STATE_FILE = BASE_DIR / "state" / "posted_houses.json"

AUDIO_TRACKS = {
    "forest_rain_birds": (
        "ambience_01_forest_rain_birds.mp3",
        "Soft Forest Rain & Woodland Birdsong",
    ),
    "window_rain_fireplace": (
        "ambience_02_window_rain_fireplace.mp3",
        "Rain on Window & Crackling Fireplace",
    ),
    "deep_woods_rain": (
        "ambience_03_deep_woods_rain.mp3",
        "Gentle Deep-Forest Rainfall",
    ),
    "forest_stream_birds": (
        "ambience_04_forest_stream_birds.mp3",
        "Woodland Stream & Morning Birds",
    ),
}

# 12 curated Treehouse episodes
TREE_EPISODES = [
    {
        "key": "tree_01",
        "badge": "TREEHOUSE SANCTUARY",
        "cover_title": "TWILIGHT CANOPY TREEHOUSE",
        "cover_subtitle": "40 Feet Above the Misty Pines",
        "scenes": [
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_02_interior_living.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_04_morning_balcony.jpg",
        ],
        "beats": [
            ("ARRIVAL AT DUSK", "Would you live 40 feet up in the pines?"),
            ("LIVING IN THE TREES", "A living tree trunk right inside the warm cedar lounge"),
            ("RAINY NIGHT LOFT", "Fall asleep beneath a rain-kissed glass skylight"),
            ("MORNING ABOVE THE MIST", "Rate this treehouse 1–10 · Save for your dream home"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "Would you trade city noise for a quiet night 40 feet up in the pines? 🌲✨",
    },
    {
        "key": "tree_02",
        "badge": "TREEHOUSE RETREAT",
        "cover_title": "SPIRAL REDWOOD TREEHOUSE",
        "cover_subtitle": "Climb Into a Glowing Forest Hideaway",
        "scenes": [
            "tree/tree_05_spiral_stairs.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_02_interior_living.jpg",
            "tree/tree_01_exterior_dusk.jpg",
        ],
        "beats": [
            ("HIDDEN STAIRWAY", "Every evening begins with a lantern-lit spiral climb"),
            ("WINDOW READING NOOK", "Warm tea, rainy branches & complete stillness"),
            ("FIREPLACE IN THE CANOPY", "Crackling wood stove framed by arched forest glass"),
            ("YOUR SKY SANCTUARY", "Tag someone you'd spend a weekend here with 🌿"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "A lantern-lit spiral staircase leading straight into the treetops 🏮🌲",
    },
    {
        "key": "tree_03",
        "badge": "RAINY TREEHOUSE",
        "cover_title": "RAINY NIGHT TREEHOUSE LOFT",
        "cover_subtitle": "Glass Skylight & Warm Cedar Glow",
        "scenes": [
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_04_morning_balcony.jpg",
        ],
        "beats": [
            ("RAIN ON THE SKYLIGHT", "Imagine listening to soft forest rain from this bed"),
            ("COZY CORNER", "Built-in timber bench wrapped in misty evergreens"),
            ("GLOWING IN THE MIST", "Suspended by rope bridge between ancient pines"),
            ("SUNRISE COFFEE", "Wake up above the clouds · Save for calm vibes ✨"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Nothing beats falling asleep to gentle rain on a treehouse glass roof 🌧️🪵",
    },
    {
        "key": "tree_04",
        "badge": "SUNRISE TREEHOUSE",
        "cover_title": "MORNING ABOVE THE CLOUDS",
        "cover_subtitle": "Cedar Balcony & Misty Valley Views",
        "scenes": [
            "tree/tree_04_morning_balcony.jpg",
            "tree/tree_02_interior_living.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_05_spiral_stairs.jpg",
        ],
        "beats": [
            ("GOLDEN HOUR DECK", "First sip of morning coffee high above the valley"),
            ("NATURAL TIMBER WARMTH", "Built organically around a century-old evergreen"),
            ("SLOW AFTERNOONS", "Books, warm sconce light & endless pine views"),
            ("CLIMB INTO PEACE", "Could you live here all year? Comment 1–10 🌲"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "Waking up to golden sunbeams and drifting valley mist from your treehouse balcony ☀️🌲",
    },
    {
        "key": "tree_05",
        "badge": "COZY TREEHOUSE",
        "cover_title": "ARCHED GLASS TREEHOUSE",
        "cover_subtitle": "Where Architecture Meets Ancient Woods",
        "scenes": [
            "tree/tree_02_interior_living.jpg",
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_04_morning_balcony.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
        ],
        "beats": [
            ("FOREST CATHEDRAL WINDOWS", "Floor-to-ceiling views of emerald misty treetops"),
            ("BRIDGE TO SOLITUDE", "Cross the timber walkway into total quiet"),
            ("ABOVE THE WORLD", "Sunlit wrap-around deck wrapped in pine scent"),
            ("COZY EVENING GLOW", "Save this sanctuary for your dream escape ✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "When a real mossy pine grows right through your living room ceiling 🪵🔥",
    },
    {
        "key": "tree_06",
        "badge": "FOREST TREEHOUSE",
        "cover_title": "QUIET READING TREEHOUSE",
        "cover_subtitle": "Raindrops, Books & Steaming Tea",
        "scenes": [
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_05_spiral_stairs.jpg",
            "tree/tree_02_interior_living.jpg",
        ],
        "beats": [
            ("THE PERFECT NOOK", "No traffic, no alarms—just rain on pine needles"),
            ("SKYLIGHT DREAMS", "Cozy knit throws under a misty glass ceiling"),
            ("REDWOOD ASCENT", "Handcrafted cedar stairs circling ancient bark"),
            ("HEARTH & STILLNESS", "Would you stay a week or forever? 🌿"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "The ultimate rainy-day reading nook suspended high in the forest canopy 📖🌧️",
    },
    {
        "key": "tree_07",
        "badge": "LUXURY TREEHOUSE",
        "cover_title": "SUSPENDED PINE SANCTUARY",
        "cover_subtitle": "Two-Story Cedar Home in the Trees",
        "scenes": [
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_05_spiral_stairs.jpg",
            "tree/tree_02_interior_living.jpg",
            "tree/tree_06_reading_nook.jpg",
        ],
        "beats": [
            ("STORYBOOK EXTERIOR", "Two levels of warm glowing cedar in ancient pines"),
            ("LANTERN STAIRCASE", "Glowing steps winding up through forest mist"),
            ("WARM HEARTH LOUNGE", "Wood stove crackle with panoramic tree views"),
            ("PEACEFUL READING CORNER", "Save this cozy retreat · Rate it 1–10 ✨"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "A two-story cedar treehouse linked by a glowing suspension bridge 🌉🌲",
    },
    {
        "key": "tree_08",
        "badge": "CANOPY LIVING",
        "cover_title": "OFF-GRID TREEHOUSE LIFE",
        "cover_subtitle": "Simple, Warm & High Above the Ground",
        "scenes": [
            "tree/tree_05_spiral_stairs.jpg",
            "tree/tree_04_morning_balcony.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_01_exterior_dusk.jpg",
        ],
        "beats": [
            ("STEP ABOVE THE NOISE", "Leave the rush behind at the base of the redwood"),
            ("SUNRISE RITUAL", "Fresh mountain air & golden light on cedar rails"),
            ("STORM-WATCHING LOFT", "Safe, warm & glowing while rain taps the glass"),
            ("HOME IN THE CANOPY", "Who would you bring to this treehouse? 🌲"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "Off-grid living never looked this warm—high up in an ancient redwood 🌲✨",
    },
    {
        "key": "tree_09",
        "badge": "TREEHOUSE ESCAPE",
        "cover_title": "MISTY WOODS TREEHOUSE",
        "cover_subtitle": "Lantern Light & Rainy Skylights",
        "scenes": [
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_02_interior_living.jpg",
            "tree/tree_05_spiral_stairs.jpg",
            "tree/tree_01_exterior_dusk.jpg",
        ],
        "beats": [
            ("SLOW RAINY MORNINGS", "Wrapped in warm wool under a canopy skylight"),
            ("CEDAR & FIRE", "Golden stove fire lighting up natural wood walls"),
            ("HANDCRAFTED ASCENT", "Curving timber stairs hugged by mossy bark"),
            ("TWILIGHT GLOW", "Save if this is your dream getaway 🌿"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "Rainy skies outside, glowing wood stove inside—pure treehouse magic 🌧️🔥",
    },
    {
        "key": "tree_10",
        "badge": "DREAM TREEHOUSE",
        "cover_title": "SUNLIT CEDAR TREEHOUSE",
        "cover_subtitle": "Panoramic Valley Views & Cozy Wood",
        "scenes": [
            "tree/tree_04_morning_balcony.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
        ],
        "beats": [
            ("VALLEY SUNRISE", "Morning mist drifting softly beneath your balcony"),
            ("QUIET TEA BREAK", "Bay-window cushions overlooking quiet evergreens"),
            ("BLUE-HOUR MAGIC", "Amber windows shining deep inside the woods"),
            ("NIGHTTIME SANCTUARY", "Rate this treehouse 1–10 in the comments ✨"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "From golden valley sunrise to cozy rainy nights—living among the pines 🌅🌲",
    },
    {
        "key": "tree_11",
        "badge": "CANOPY SANCTUARY",
        "cover_title": "COZY TIMBER TREEHOUSE",
        "cover_subtitle": "Warm Glow Deep Inside the Pines",
        "scenes": [
            "tree/tree_02_interior_living.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_03_rainy_bedroom.jpg",
            "tree/tree_05_spiral_stairs.jpg",
        ],
        "beats": [
            ("CRAFTED IN CEDAR", "Where a living forest trunk anchors the whole home"),
            ("WINDOW TO THE WOODS", "Curl up with a book as mist rolls through the trees"),
            ("PEACEFUL SLEEP", "Soft Edison lamps & rain on angled glass"),
            ("HIDDEN IN THE CANOPY", "Save this for peaceful dream-home inspiration 🌿"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Every corner crafted from warm cedar and framed by misty forest glass 🪵🌲",
    },
    {
        "key": "tree_12",
        "badge": "TREEHOUSE LIVING",
        "cover_title": "SECRET FOREST TREEHOUSE",
        "cover_subtitle": "Suspension Bridge & Warm Hearth",
        "scenes": [
            "tree/tree_01_exterior_dusk.jpg",
            "tree/tree_04_morning_balcony.jpg",
            "tree/tree_06_reading_nook.jpg",
            "tree/tree_02_interior_living.jpg",
        ],
        "beats": [
            ("CROSS THE BRIDGE", "A hidden timber refuge perched in old-growth pines"),
            ("BREATHE THE MORNING", "Golden sunlight breaking through valley fog"),
            ("QUIET SANCTUARY", "Steaming tea & soft raindrops by the window"),
            ("WARM EVENINGS", "Would you move here tomorrow? Comment below ✨"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "Step across the rope bridge into a quiet sanctuary high above the forest floor 🌲✨",
    },
]

# 12 curated Forest Cabin episodes
FOREST_EPISODES = [
    {
        "key": "forest_01",
        "badge": "HIDDEN FOREST CABIN",
        "cover_title": "CREEKSIDE A-FRAME CABIN",
        "cover_subtitle": "Glowing Timber Retreat by the Stream",
        "scenes": [
            "forest/forest_01_exterior_twilight.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_04_deck_soaking.jpg",
        ],
        "beats": [
            ("BY THE WOODLAND STREAM", "Could you live in this hidden forest A-frame?"),
            ("STONE FIREPLACE WARMTH", "Crackling hearth & towering evergreen views"),
            ("A-FRAME RAINY LOFT", "Drift asleep facing a wall of misty pines"),
            ("STEAMING CEDAR DECK", "Rate this forest cabin 1–10 · Save for later ✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "A glowing A-frame cabin beside a mossy woodland stream—would you live here? 🏡🌲",
    },
    {
        "key": "forest_02",
        "badge": "DEEP WOODS RETREAT",
        "cover_title": "COZY STONE-HEARTH CABIN",
        "cover_subtitle": "Crackling Fire & Rainy Pine Glass",
        "scenes": [
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_06_evening_porch.jpg",
        ],
        "beats": [
            ("WARMTH IN THE WOODS", "River-stone fireplace glowing against rainy glass"),
            ("QUIET UPPER LOFT", "Lantern light & woven linen under timber beams"),
            ("GOLDEN FOREST MORNING", "Sunbeams pouring onto a handcrafted oak table"),
            ("TWILIGHT PORCH", "Woodsmoke drifting gently into the pines 🌿"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Rain tapping on floor-to-ceiling windows while the stone fireplace crackles softly 🔥🌧️",
    },
    {
        "key": "forest_03",
        "badge": "FOREST SANCTUARY",
        "cover_title": "CEDAR DECK & STEAMING TUB",
        "cover_subtitle": "Dusk Over Misty Evergreen Mountains",
        "scenes": [
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_01_exterior_twilight.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_03_rainy_loft.jpg",
        ],
        "beats": [
            ("DUSK ON THE TERRACE", "Warm sunken soaking tub surrounded by cool mist"),
            ("TUCKED BY THE CREEK", "Mossy stepping stones leading to amber glass"),
            ("COZY FIRESIDE LOUNGE", "Plush blankets, hot tea & crackling logs"),
            ("A-FRAME NIGHTS", "Tag someone who needs this forest escape ✨"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "A steaming cedar soaking tub overlooking misty mountain pines at blue hour ♨️🌲",
    },
    {
        "key": "forest_04",
        "badge": "LOG CABIN LIVING",
        "cover_title": "SECRET LOG CABIN IN WOODS",
        "cover_subtitle": "Chimney Smoke & Lantern-Lit Porch",
        "scenes": [
            "forest/forest_06_evening_porch.jpg",
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_04_deck_soaking.jpg",
        ],
        "beats": [
            ("OFF THE BEATEN PATH", "Dark timber logs & warm lantern glow in deep mist"),
            ("SLOW SUNLIT BREAKFAST", "Fresh bread, steaming mugs & sunlit pine views"),
            ("HEARTH & TIMBER", "Natural stone chimney anchoring a cozy lounge"),
            ("EVENING STILLNESS", "Would you stay a weekend or a lifetime? 🌿"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "Soft chimney smoke rising into tall mossy evergreens—pure woodland peace 🪵🌲",
    },
    {
        "key": "forest_05",
        "badge": "A-FRAME LOFT",
        "cover_title": "RAINY FOREST LOFT BEDROOM",
        "cover_subtitle": "Triangular Glass Facing Misty Pines",
        "scenes": [
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_01_exterior_twilight.jpg",
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_06_evening_porch.jpg",
        ],
        "beats": [
            ("WAKE UP TO EVERGREENS", "A full triangular glass wall into the quiet forest"),
            ("CREEKSIDE GLOW", "Warm amber rooms reflecting in a gentle stream"),
            ("SUNLIT OAK TABLE", "Morning light pouring through black-framed glass"),
            ("QUIET TIMBER PORCH", "Save this cabin for your calm dream-home list ✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "Imagine waking up in this timber A-frame loft surrounded by misty evergreens 🌲🪟",
    },
    {
        "key": "forest_06",
        "badge": "MORNING CABIN",
        "cover_title": "SUNLIT FOREST KITCHEN",
        "cover_subtitle": "Slow Living Deep Inside the Woods",
        "scenes": [
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_06_evening_porch.jpg",
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_02_fireplace_living.jpg",
        ],
        "beats": [
            ("GOLDEN MORNING LIGHT", "Quiet coffee with sunlight slicing through pine trees"),
            ("WOODLAND TRAIL", "Dark timber porch tucked beneath ancient boughs"),
            ("MISTY EVENING SOAK", "String lights glowing over a steaming cedar deck"),
            ("FIRESIDE NIGHTS", "Rate this cozy forest home 1–10 🔥"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "Slow mornings in a sunlit Scandinavian-rustic forest cabin ☀️☕",
    },
    {
        "key": "forest_07",
        "badge": "FOREST ARCHITECTURE",
        "cover_title": "GLASS CABIN BY THE STREAM",
        "cover_subtitle": "Modern Warmth in Ancient Woods",
        "scenes": [
            "forest/forest_01_exterior_twilight.jpg",
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_03_rainy_loft.jpg",
        ],
        "beats": [
            ("STEPPING STONES HOME", "Follow the mossy stream straight to warm light"),
            ("HANDCRAFTED WARMTH", "Solid oak, stone counters & sunlit evergreens"),
            ("TWILIGHT TERRACE", "Warm water, cool pine air & zero distractions"),
            ("RAINY LOFT REST", "Could you live off-grid here? Comment below 🌲"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Mossy stepping stones, gentle flowing stream, and glowing A-frame glass 🌊🏡",
    },
    {
        "key": "forest_08",
        "badge": "WOODLAND SHELTER",
        "cover_title": "MISTY EVERGREEN CABIN",
        "cover_subtitle": "Fireplace Glow & Quiet Rain",
        "scenes": [
            "forest/forest_06_evening_porch.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_01_exterior_twilight.jpg",
        ],
        "beats": [
            ("DEEP IN THE PINES", "A quiet log refuge glowing through evening fog"),
            ("CRACKLING HEARTH", "Soft wool blankets beside a towering stone fire"),
            ("COZY ATTIC SANCTUARY", "Warm brass lamps & rain-streaked forest views"),
            ("CREEKSIDE NIGHTFALL", "Save this cozy forest tour for later ✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "When the mist settles over the forest and the cabin lanterns switch on 🏮🌲",
    },
    {
        "key": "forest_09",
        "badge": "COZY CABIN TOUR",
        "cover_title": "FIREPLACE FOREST LIVING",
        "cover_subtitle": "Cedar Beams & Rainy Evergreen Views",
        "scenes": [
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_06_evening_porch.jpg",
            "forest/forest_05_morning_kitchen.jpg",
        ],
        "beats": [
            ("THE HEART OF THE CABIN", "Stone fire crackling under soaring cedar rafters"),
            ("MOUNTAIN MIST DECK", "Step outside to warm lights & steaming cedar"),
            ("QUIET TIMBER PORCH", "Rocking chair overlooking mossy woodland trails"),
            ("MORNING SUNBEAMS", "Rate this sanctuary 1–10 🌿"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "Soaring cedar rafters, stone hearth warmth, and quiet evergreen mist 🔥🌲",
    },
    {
        "key": "forest_10",
        "badge": "FOREST HIDEAWAY",
        "cover_title": "RAINY WOODS SANCTUARY",
        "cover_subtitle": "Steaming Cedar Deck & Warm Loft",
        "scenes": [
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_05_morning_kitchen.jpg",
            "forest/forest_01_exterior_twilight.jpg",
        ],
        "beats": [
            ("MISTY MOUNTAIN AIR", "String-lit wooden terrace hidden in tall firs"),
            ("PEACEFUL LOFT BED", "Lantern glow against a tall triangular forest view"),
            ("SLOW MORNING TEA", "Warm oak kitchen flooded with soft pine light"),
            ("STREAM-SIDE RETREAT", "Would you spend winter here? Comment below ✨"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Hidden in misty mountain firs with a warm cedar soaking tub on the deck 🌲♨️",
    },
    {
        "key": "forest_11",
        "badge": "SLOW LIVING CABIN",
        "cover_title": "DEEP FOREST A-FRAME",
        "cover_subtitle": "Where Time Slows Down Completely",
        "scenes": [
            "forest/forest_01_exterior_twilight.jpg",
            "forest/forest_06_evening_porch.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_05_morning_kitchen.jpg",
        ],
        "beats": [
            ("TWILIGHT REFLECTION", "Amber cabin windows shining over a rocky brook"),
            ("TIMBER & STONE", "Quiet woodland porch with stacked firewood ready"),
            ("COZY HEARTH NIGHTS", "Sink into linen cushions by the crackling fire"),
            ("SUNLIT MORNINGS", "Save for peaceful dream-cabin inspiration 🌿"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "No rush, no city noise—just a stream, tall pines, and warm timber light 🏡🌊",
    },
    {
        "key": "forest_12",
        "badge": "WOODLAND ESCAPE",
        "cover_title": "PEACEFUL PINEWOOD CABIN",
        "cover_subtitle": "Loft Views, Warm Fire & Forest Rain",
        "scenes": [
            "forest/forest_03_rainy_loft.jpg",
            "forest/forest_04_deck_soaking.jpg",
            "forest/forest_02_fireplace_living.jpg",
            "forest/forest_06_evening_porch.jpg",
        ],
        "beats": [
            ("SHELTER FROM THE RAIN", "Warm timber loft surrounded by swaying evergreens"),
            ("DUSK SOAKING DECK", "Rain-wet cedar boards under soft amber bulbs"),
            ("EVENING FIREPLACE", "Warm drinks, soft blankets & glowing embers"),
            ("QUIET FOREST HOME", "Who would you bring to this cabin? 🌲✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "The kind of quiet forest cabin you never want to leave 🌧️🔥",
    },
]

# 12 curated Underground Earth Home episodes
UNDERGROUND_EPISODES = [
    {
        "key": "underground_01",
        "badge": "UNDERGROUND EARTH HOME",
        "cover_title": "HIDDEN HILLSIDE EARTH HOME",
        "cover_subtitle": "Built Right Into a Mossy Forest Hill",
        "scenes": [
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_03_curved_earth_home.jpg",
            "underground/underground_02_hobbit_hillside.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
        ],
        "beats": [
            ("BENEATH THE MOSSY HILL", "Would you live inside an underground earth home?"),
            ("ORGANIC CURVED WALLS", "Sculpted earth-sheltered architecture under green hills"),
            ("STORYBOOK HILLSIDE DOOR", "Natural insulation keeps it cozy all year round"),
            ("SERENE EARTH SANCTUARY", "Rate this underground home 1–10 · Save for later ✨"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "Built seamlessly beneath a mossy forest hillside—would you live underground? 🌿🏡",
    },
    {
        "key": "underground_02",
        "badge": "EARTH-SHELTERED LIVING",
        "cover_title": "SWISS CURVED EARTH HOUSE",
        "cover_subtitle": "Modern Organic Underground Architecture",
        "scenes": [
            "underground/underground_03_curved_earth_home.jpg",
            "underground/underground_06_swiss_earth_arch.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_01_hillside_entry.jpg",
        ],
        "beats": [
            ("SCULPTED INTO EARTH", "Flowing curved walls tucked beneath a living meadow"),
            ("NATURAL THERMAL SHELTER", "Warm in winter, naturally cool all summer long"),
            ("REFLECTED IN STILL WATER", "A tranquil lily pond framing hidden earth domes"),
            ("TWILIGHT WOODLAND ENTRY", "Could you see yourself living here? 🌿"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "No sharp corners—just flowing organic walls sheltered beneath living green hills 🏡🌱",
    },
    {
        "key": "underground_03",
        "badge": "UNDERGROUND SANCTUARY",
        "cover_title": "COZY HILLSIDE HOBBIT HOME",
        "cover_subtitle": "Grass Roof, Timber Arches & Quiet Woods",
        "scenes": [
            "underground/underground_02_hobbit_hillside.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_03_curved_earth_home.jpg",
        ],
        "beats": [
            ("ROUND WOODEN DOORWAY", "Step beneath a living green hill into total calm"),
            ("GLOWING FOREST HEARTH", "Curved cedar roof & warm amber glass at dusk"),
            ("MOUNTAIN TURF SHELTER", "Centuries-old earth-roof design built for peace"),
            ("LIVING WITH NATURE", "Tag someone who dreams of an earth home ✨"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Living roof, round timber door, and cozy glowing warmth hidden inside the hill 🌿🚪",
    },
    {
        "key": "underground_04",
        "badge": "EARTH ARCHITECTURE",
        "cover_title": "GREEN-ROOF TURF SANCTUARY",
        "cover_subtitle": "Hidden Beneath Lush Mountain Grass",
        "scenes": [
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_06_swiss_earth_arch.jpg",
        ],
        "beats": [
            ("MERGED WITH THE LAND", "A cozy earth-covered home beneath misty peaks"),
            ("WARM FOREST ENTRANCE", "Stone stepping path leading into glowing oak rooms"),
            ("PEACEFUL WATER GARDEN", "Earth homes designed to disappear into greenery"),
            ("TIMELESS SHELTER", "Rate this underground living style 1–10 🌿"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "When your roof is a lush green hillside—timeless earth-sheltered architecture 🏔️🌱",
    },
    {
        "key": "underground_05",
        "badge": "SECRET EARTH HOME",
        "cover_title": "UNDERGROUND POND RETREAT",
        "cover_subtitle": "Hidden Earth Domes & Mirror Water",
        "scenes": [
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_03_curved_earth_home.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_02_hobbit_hillside.jpg",
        ],
        "beats": [
            ("HIDDEN BY THE POND", "Organic earth homes mirrored in tranquil water"),
            ("CURVED LIGHTWELLS", "Soft natural light flowing under a grass blanket"),
            ("TWILIGHT WOODLAND GLOW", "Cozy bookshelves & warm lamps inside the hill"),
            ("STORYBOOK SOLITUDE", "Save this underground home for inspiration ✨"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "An entire community of curved underground earth homes around a tranquil lily pond 🪷🏡",
    },
    {
        "key": "underground_06",
        "badge": "HILLSIDE SANCTUARY",
        "cover_title": "GLOWING FOREST EARTH HOME",
        "cover_subtitle": "Oak Arches Tucked Under Ancient Pines",
        "scenes": [
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_06_swiss_earth_arch.jpg",
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_02_hobbit_hillside.jpg",
        ],
        "beats": [
            ("SECRET HILLSIDE GLOW", "Warm cedar & glass nestled beneath tall evergreens"),
            ("CURVED EARTH VAULTS", "Built right into the hillside for silent serenity"),
            ("NORDIC TURF ROOF", "Thick mossy earth insulating against wild weather"),
            ("COZY GARDEN GATE", "Would you trade an apartment for this? 🌿"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "Warm amber light glowing from beneath a fern-covered forest hillside at dusk 🌿✨",
    },
    {
        "key": "underground_07",
        "badge": "MODERN EARTH HOME",
        "cover_title": "ORGANIC UNDERGROUND VILLA",
        "cover_subtitle": "Smooth Arches & Living Grass Roofs",
        "scenes": [
            "underground/underground_06_swiss_earth_arch.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_03_curved_earth_home.jpg",
            "underground/underground_01_hillside_entry.jpg",
        ],
        "beats": [
            ("ARCHITECTURE OF THE EARTH", "Curved concrete & living meadows working as one"),
            ("STILL WATER COURTYARD", "Quiet greenery wrapping every window view"),
            ("SUNLIT EARTH ARCHES", "Designed to hug the landscape without breaking it"),
            ("FOREST TWILIGHT HAVEN", "Rate this underground home 1–10 ✨"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "Modern organic architecture carved gracefully into a green hillside 🏡🌿",
    },
    {
        "key": "underground_08",
        "badge": "EARTH HOME LIVING",
        "cover_title": "BENEATH THE GREEN HILLS",
        "cover_subtitle": "Quiet, Insulated & Surrounded by Nature",
        "scenes": [
            "underground/underground_02_hobbit_hillside.jpg",
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_06_swiss_earth_arch.jpg",
        ],
        "beats": [
            ("STEP INTO A STORYBOOK", "Mossy grass roofs & warm handcrafted wood"),
            ("MOUNTAIN VALLEY SHELTER", "Earth-built walls standing strong for generations"),
            ("WOODLAND STONE PATH", "Rain-kissed stones leading into a glowing lounge"),
            ("COZY EARTH DESIGN", "Save if you'd love living closer to nature 🌿"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Naturally silent, naturally insulated—why underground earth homes feel so peaceful 🌱🏡",
    },
    {
        "key": "underground_09",
        "badge": "SUBTERRANEAN RETREAT",
        "cover_title": "MOSSY HILLSIDE SANCTUARY",
        "cover_subtitle": "Warm Timber Inside Living Earth",
        "scenes": [
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_02_hobbit_hillside.jpg",
            "underground/underground_05_turf_mountain_home.jpg",
        ],
        "beats": [
            ("HIDDEN IN THE FERNS", "A glowing glass doorway carved into the forest slope"),
            ("REFLECTING POND CALM", "Curved white domes framed by lush foliage"),
            ("RUSTIC ROUND DOOR", "Warm timber tucked snugly beneath green turf"),
            ("HIGHLAND EARTH HOME", "Could you live underground? Comment 1–10 ✨"),
        ],
        "audio_key": "forest_stream_birds",
        "caption_hook": "Stone walls, mossy fern roofs, and warm glowing rooms tucked under the pines 🌿🏮",
    },
    {
        "key": "underground_10",
        "badge": "ECO EARTH HOME",
        "cover_title": "LIVING-ROOF EARTH RETREAT",
        "cover_subtitle": "Cool in Summer, Warm All Winter",
        "scenes": [
            "underground/underground_03_curved_earth_home.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
        ],
        "beats": [
            ("ZERO STRAIGHT LINES", "Sculpted earth shelters covered in wildflowers"),
            ("FOREST FLOOR WARMTH", "Curved timber eaves & glowing interior bookshelves"),
            ("NORDIC GREEN ROOF", "Blends completely into the surrounding hills"),
            ("TRANQUIL WATERFRONT", "Save this eco-home for future inspiration 🌿"),
        ],
        "audio_key": "forest_rain_birds",
        "caption_hook": "Eco-friendly living roofs that stay cozy in winter and cool in summer 🌱🏡",
    },
    {
        "key": "underground_11",
        "badge": "HIDDEN ARCHITECTURE",
        "cover_title": "TURF & STONE EARTH HOME",
        "cover_subtitle": "Cozy Shelter Beneath Wild Hills",
        "scenes": [
            "underground/underground_05_turf_mountain_home.jpg",
            "underground/underground_02_hobbit_hillside.jpg",
            "underground/underground_06_swiss_earth_arch.jpg",
            "underground/underground_01_hillside_entry.jpg",
        ],
        "beats": [
            ("SHELTERED BY EARTH", "Classic turf-covered walls facing dramatic peaks"),
            ("COZY GARDEN ENTRANCE", "Round wooden door framed by wildflowers & moss"),
            ("SCULPTURAL ARCHWAYS", "Modern earth engineering meets organic beauty"),
            ("DUSK UNDER THE PINES", "Who would you share this hidden home with? ✨"),
        ],
        "audio_key": "window_rain_fireplace",
        "caption_hook": "From historic turf homes to modern hillside sanctuaries—living beneath the earth 🏔️🌿",
    },
    {
        "key": "underground_12",
        "badge": "EARTH SANCTUARY",
        "cover_title": "SECRET HILLSIDE HAVEN",
        "cover_subtitle": "Peaceful Living Under the Forest Floor",
        "scenes": [
            "underground/underground_06_swiss_earth_arch.jpg",
            "underground/underground_01_hillside_entry.jpg",
            "underground/underground_04_earth_pond_retreat.jpg",
            "underground/underground_03_curved_earth_home.jpg",
        ],
        "beats": [
            ("CURVED IN HARMONY", "Organic white vaults tucked under lush turf"),
            ("WARM WOODLAND GLOW", "Amber light spilling across rain-wet stepping stones"),
            ("PEACEFUL LILY POND", "Quiet reflection surrounded by green hillsides"),
            ("YOUR HIDDEN SANCTUARY", "Rate this earth home 1–10 in the comments 🌿"),
        ],
        "audio_key": "deep_woods_rain",
        "caption_hook": "Tucked quietly beneath living grass and tall pines—would you live here? 🌿✨",
    },
]

CATEGORY_HASHTAGS = {
    "tree": "#Treehouse #TreehouseLiving #ForestTreehouse #CozyHome #DreamHome #CabinLife #NatureRetreat #ArchitectureLovers #TinyHouse #OffGridLiving #CozyVibes #WoodlandEscape",
    "forest": "#ForestCabin #CabinInTheWoods #AFrameCabin #CozyCabin #DreamHome #NatureRetreat #ArchitectureLovers #WoodlandCabin #OffGridLiving #CozyVibes #FireplaceVibes #SlowLiving",
    "underground": "#UndergroundHouse #EarthHouse #EarthShelteredHome #HobbitHouse #EcoArchitecture #GreenRoof #DreamHome #UniqueHomes #ArchitectureLovers #CozyVibes #OffGridLiving #NatureRetreat",
}


def load_posted_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"posted": []}


def save_posted_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_interleaved_catalog() -> list[dict]:
    """Interleave Treehouse -> Forest Cabin -> Underground Home evenly across all 36 episodes."""
    catalog = []
    max_len = max(len(TREE_EPISODES), len(FOREST_EPISODES), len(UNDERGROUND_EPISODES))
    for i in range(max_len):
        for cat, items in (
            ("tree", TREE_EPISODES),
            ("forest", FOREST_EPISODES),
            ("underground", UNDERGROUND_EPISODES),
        ):
            if i < len(items):
                ep = dict(items[i])
                audio_file, audio_label = AUDIO_TRACKS[ep["audio_key"]]
                ep["category"] = cat
                ep["id"] = f"house:{ep['key']}"
                ep["slug"] = f"house_{ep['key']}"
                ep["audio_file"] = str(AUDIO_DIR / audio_file)
                ep["audio_label"] = audio_label
                ep["scene_paths"] = [str(HOUSES_DIR / rel) for rel in ep["scenes"]]
                ep["hashtags"] = CATEGORY_HASHTAGS[cat]
                catalog.append(ep)
    return catalog


def pick_next_episode(posted_ids: set[str], total_posted: int = 0) -> dict:
    """Pick next unposted episode; cycles cleanly with fresh variant IDs once all 36 have aired."""
    catalog = build_interleaved_catalog()
    for ep in catalog:
        if ep["id"] not in posted_ids:
            return ep

    # Cycle 2+: rotate cleanly through catalog with shifted scene order & cycle tag
    cycle_num = (total_posted // len(catalog)) + 1
    base = dict(catalog[total_posted % len(catalog)])
    shift = cycle_num % len(base["scene_paths"])
    if shift:
        base["scene_paths"] = base["scene_paths"][shift:] + base["scene_paths"][:shift]
    base["id"] = f"{base['id']}:c{cycle_num}"
    base["slug"] = f"{base['slug']}_c{cycle_num}"
    return base


if __name__ == "__main__":
    cat = build_interleaved_catalog()
    print(f"Total curated Living House episodes: {len(cat)}")
    for ep in cat[:6]:
        print(f"  {ep['id']} [{ep['category']}] -> {ep['cover_title']} ({ep['audio_label']})")
