"""Column schemas for the State/UT and city annexures of MoRTH "Road Accidents in India".

Each schema describes the data columns (from column 3 onwards; col 1 = S.No, col 2 = name)
as a list of dicts with keys: year, road, dim1, cat1, dim2, cat2, metric.

Schemas are keyed by the annexure *title* concept, not only by number, because annexure
numbering can shift between editions. `ANNEXURES` maps the 2024 edition's annexure ids to
(title keywords, schema builder).
"""

Y4 = [2021, 2022, 2023, 2024]

# ---- reusable category lists -------------------------------------------------------------
ROAD_USERS = ["Pedestrians", "Bicycles", "Two Wheelers", "Auto Rickshaws",
              "Cars, Taxis, Vans & LMV", "Trucks/Lorries", "Buses",
              "Other Non-Motorised Vehicles (incl. E-rickshaw)", "Others"]
IMPACTING = ["Pedestrian", "Bicycles", "Two Wheelers", "Auto Rickshaws",
             "Cars, Taxis, Vans & LMV", "Trucks/Lorries", "Buses",
             "Other Non-Motorised Vehicles (incl. E-rickshaw)", "Others"]
VIOLATIONS = ["Over-speeding", "Drunken driving / alcohol & drugs", "Driving on wrong side",
              "Jumping red light", "Use of mobile phone", "Others"]
NH_AGENCY = ["NHAI", "State PWD", "Other department"]
COLLISION = ["Hit and run", "With parked vehicle", "Hit from back", "Hit from side",
             "Run off road", "Fixed object", "Vehicle overturn", "Head on collision", "Others"]
ENVIRONMENT = ["Residential area", "Institutional area", "Market/commercial area", "Open area", "Others"]
ROAD_FEATURES = ["Straight road", "Curved road", "Bridge", "Culvert", "Pot holes", "Steep grade",
                 "Ongoing road works/under construction", "Others"]
JUNCTIONS = ["T-junction", "Y-junction", "Four arm junction", "Staggered junction", "Round about junction"]
TRAFFIC_CONTROL = ["Traffic light signal", "Police controlled", "Stop sign", "Flashing signal/blinker",
                   "Uncontrolled"]
WEATHER = ["Sunny/clear", "Rainy", "Foggy & misty", "Hail/sleet", "Others"]
VEHICLE_AGE = ["Less than 5 years", "5-10 years", "10-15 years", "More than 15 years", "Age not known"]
LOAD = ["Normally loaded", "Overloaded/hanging", "Empty", "Not known", "Total"]
AGE_BANDS = ["<18", "18-25", "25-35", "35-45", "45-60", "60+", "Age not known"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December", "Total"]
TIME_SLOTS = ["06-09 (day)", "09-12 (day)", "12-15 (day)", "15-18 (day)", "18-21 (night)",
              "21-24 (night)", "00-03 (night)", "03-06 (night)", "Unknown", "Total"]
LICENCE = ["Valid permanent licence", "Learner's licence", "Without licence", "Others (not known)", "Total"]

# metric bundles
KGM = ["accidents", "killed", "grievous_injured", "minor_injured"]               # 4-col bundle
KGMT = KGM + ["injured"]                                                          # 5-col bundle
KGMT_R = ["accidents", "accidents_rank", "killed", "killed_rank",
          "grievous_injured", "minor_injured", "injured"]                         # 7-col bundle w/ ranks


def C(metric, year=2024, road="All roads", dim1="", cat1="", dim2="", cat2=""):
    return dict(year=year, road=road, dim1=dim1, cat1=cat1, dim2=dim2, cat2=cat2, metric=metric)


def bundle(dim, cats, metrics_by_cat, road="All roads", **kw):
    """metrics_by_cat: list of metric lists (one per category) or a single list for all."""
    out = []
    for i, c in enumerate(cats):
        ms = metrics_by_cat[i] if isinstance(metrics_by_cat[0], list) else metrics_by_cat
        for m in ms:
            out.append(C(m, road=road, dim1=dim, cat1=c, **kw))
    return out


def state_trend_full(base):
    """Annexure 2/3/4 layout: 4 yrs number, 2024 rank, 4 yrs share, 4 yrs per-lakh, 2022 per-10k veh, 2022 per-10k km."""
    cols = [C(base, y) for y in Y4] + [C(base + "_rank", 2024)]
    cols += [C(base + "_share_pct", y) for y in Y4]
    cols += [C(base + "_per_lakh_pop", y) for y in Y4]
    cols += [C(base + "_per_10k_vehicles", 2022), C(base + "_per_10k_km_road", 2022)]
    return cols


def trend_rank(base, road="All roads", rank=True):
    cols = [C(base, y, road) for y in Y4]
    if rank:
        cols.append(C(base + "_rank", 2024, road))
    return cols


def griev_minor(road="All roads"):
    return [C("grievous_injured", road=road), C("minor_injured", road=road), C("injured", road=road)]


def nh_agency_cols(dim, cats):
    out = []
    for c in cats:
        for a in NH_AGENCY:
            out += [C("accidents", road="National Highways", dim1=dim, cat1=c, dim2="nh_agency", cat2=a),
                    C("killed", road="National Highways", dim1=dim, cat1=c, dim2="nh_agency", cat2=a)]
    return out


def violations_cols():
    return bundle("traffic_violation", VIOLATIONS, [KGMT_R] + [KGMT] * 5)


def features_cols():
    return bundle("road_feature", ROAD_FEATURES, KGMT)


def features_cols_city():
    return bundle("road_feature", ROAD_FEATURES, [KGMT_R] + [KGMT] * 7)


def junction_cols():
    return bundle("junction_type", JUNCTIONS, [KGMT_R] + [KGMT] * 4)


def traffic_control_cols():
    return bundle("traffic_control", TRAFFIC_CONTROL, [KGMT] * 4 + [KGMT_R])


def weather_cols():
    return bundle("weather", WEATHER, [KGMT_R] + [KGMT] * 4)


def victim_by_impacting(victim):
    cats = IMPACTING[1:] + ["Total"]   # pedestrians are never the impacting party in these tables
    return [C("killed", dim1="victim_road_user", cat1=victim, dim2="impacting_vehicle", cat2=c) for c in cats]


def age_sex(group, bands):
    out = []
    for b in bands:
        for s in ["Male", "Female"]:
            out.append(C("killed", dim1="age_group", cat1=b, dim2="sex", cat2=s))
    for o in out:
        o["victim_group"] = group
    return out


def road_user_sex():
    out = []
    for c in ROAD_USERS:
        for s in ["Male", "Female", "Total"]:
            out.append(C("killed", dim1="victim_road_user", cat1=c, dim2="sex", cat2=s))
        if c == "Two Wheelers":
            out.append(C("killed_rank", dim1="victim_road_user", cat1=c, dim2="sex", cat2="Total"))
    return out


def months_cols():
    out = []
    for m in MONTHS:
        for met in ["fatal_accidents", "accidents", "killed", "grievous_injured", "minor_injured", "injured"]:
            out.append(C(met, dim1="month", cat1=m))
    return out


def load_cols():
    out = []
    for i, c in enumerate(LOAD):
        ms = (["accidents", "accidents_rank", "killed", "killed_rank", "grievous_injured", "minor_injured"]
              if i < 2 else KGM)
        out += [C(m, dim1="load_condition", cat1=c) for m in ms]
    return out


def helmet_cols(device):
    out = []
    for who in ["Driver", "Passenger"]:
        for m in ["killed", "killed_rank", "grievous_injured", "minor_injured", "injured"]:
            out.append(C(m, dim1="safety_device_not_used", cat1=device, dim2="person_type", cat2=who))
    return out


def other_roads():
    R = "Other roads"
    cols = [C("fatal_accidents", y, R) for y in Y4]
    for base in ["accidents", "killed", "injured"]:
        cols += [C(base, y, R) for y in Y4] + [C(base + "_rank", 2024, R)]
    return cols


def change_cols(base):
    return [C(base, 2023), C(base, 2024), C(base + "_change", 2024), C(base + "_change_share_pct", 2024)]


# ---- annexure registry (2024 edition) ------------------------------------------------------
# id -> (geo, pdf pages, builder)
ANNEXURES = {
    "2":   ("state", [167], lambda: state_trend_full("accidents")),
    "3":   ("state", [168], lambda: state_trend_full("killed")),
    "4":   ("state", [169], lambda: state_trend_full("injured")),
    "5":   ("state", [170], lambda: trend_rank("fatal_accidents")),
    "6":   ("state", [171], lambda: trend_rank("severity")),
    "7":   ("state", [172], lambda: [C("accidents", dim1="accident_type", cat1=c) for c in
                                     ["Fatal", "Grievous injury", "Minor injury", "Non-injury", "Total"]]),
    "8":   ("state", [173], lambda: griev_minor()),
    "9":   ("state", [174], lambda: trend_rank("accidents", "National Highways")),
    "10":  ("state", [175], lambda: trend_rank("killed", "National Highways")),
    "11":  ("state", [176], lambda: trend_rank("injured", "National Highways")),
    "12":  ("state", [177], lambda: trend_rank("fatal_accidents", "National Highways")),
    "13":  ("state", [178], lambda: griev_minor("National Highways")),
    "13A": ("state", [179], lambda: [c for a in NH_AGENCY + ["Total"] for c in
                                     (C("accidents", road="National Highways", dim1="nh_agency", cat1=a),
                                      C("killed", road="National Highways", dim1="nh_agency", cat1=a))]),
    "13B": ("state", [180, 181, 182], lambda: nh_agency_cols("victim_road_user", ROAD_USERS + ["Total"])),
    "13C": ("state", [183, 184], lambda: nh_agency_cols("traffic_violation", VIOLATIONS + ["Total"])),
    "14":  ("state", [185], lambda: trend_rank("accidents", "State Highways")),
    "15":  ("state", [186], lambda: trend_rank("killed", "State Highways")),
    "16":  ("state", [187], lambda: trend_rank("injured", "State Highways", rank=False)),
    "17":  ("state", [188], lambda: trend_rank("fatal_accidents", "State Highways", rank=False)),
    "18":  ("state", [189], lambda: griev_minor("State Highways")),
    "19":  ("state", [190], other_roads),
    "20":  ("state", [191, 192], lambda: bundle("collision_type", COLLISION, KGM)),
    "21":  ("state", [193, 194], lambda: bundle("road_environment", ENVIRONMENT, KGMT)),
    "22":  ("state", [195, 196], features_cols),
    "23":  ("state", [197, 198], junction_cols),
    "24":  ("state", [199, 200], traffic_control_cols),
    "25":  ("state", [201, 202], weather_cols),
    "26":  ("state", [203, 204, 205], lambda: bundle("impacting_vehicle", IMPACTING + ["Total"], KGM)),
    "27":  ("state", [206, 207], lambda: bundle("vehicle_age", VEHICLE_AGE, [KGMT_R] + [KGMT] * 4)),
    "28":  ("state", [208], load_cols),
    "29":  ("state", [209, 210], road_user_sex),
    "29a": ("state", [211], lambda: victim_by_impacting("Pedestrians")),
    "29b": ("state", [212], lambda: victim_by_impacting("Bicycles")),
    "29c": ("state", [213], lambda: victim_by_impacting("Two Wheelers")),
    "29d": ("state", [214], lambda: victim_by_impacting("Auto Rickshaws")),
    "29e": ("state", [215], lambda: victim_by_impacting("Cars, Taxis, Vans & LMV")),
    "29f": ("state", [216], lambda: victim_by_impacting("Trucks/Lorries")),
    "29g": ("state", [217], lambda: victim_by_impacting("Buses")),
    "29h": ("state", [218], lambda: victim_by_impacting("Other Non-Motorised Vehicles (incl. E-rickshaw)")),
    "29i": ("state", [219], lambda: victim_by_impacting("Others")),
    "30":  ("state", [220], lambda: age_sex("All victims", AGE_BANDS + ["Total"])),
    "31":  ("state", [221], lambda: age_sex("Drivers", AGE_BANDS)),
    "32":  ("state", [222], lambda: age_sex("Passengers", AGE_BANDS)),
    "33":  ("state", [223], lambda: age_sex("Pedestrians", AGE_BANDS)),
    "34":  ("state", [224], lambda: [C("registered_vehicles_share_pct", y) for y in [2019, 2020, 2021, 2022]]),
    "35":  ("state", [225, 226], violations_cols),
    "36":  ("state", [227], lambda: [C("accidents", dim1="driver_licence", cat1=c) for c in LICENCE]),
    "37":  ("state", [228], lambda: helmet_cols("Helmet")),
    "38":  ("state", [229], lambda: helmet_cols("Seat belt")),
    "39":  ("state", [230], lambda: bundle("area", ["Urban", "Rural", "Total"], KGMT)),
    "40":  ("state", [231], lambda: [C("fatal_accidents", dim1="area", cat1=c) for c in ["Urban", "Rural", "Total"]]),
    "41":  ("state", [232, 233, 234, 235], months_cols),
    "42":  ("state", [236], lambda: [C("accidents", dim1="time_of_day", cat1=c) for c in TIME_SLOTS]),
    "43":  ("state", [237], lambda: change_cols("accidents")),
    "44":  ("state", [238], lambda: change_cols("killed")),   # printed header says 2021/2022; values are 2023/2024
    "45":  ("city", [239], lambda: bundle("weather", WEATHER, KGMT)),
    "46":  ("city", [240, 241], lambda: bundle("impacting_vehicle", IMPACTING, KGM)),
    "47":  ("city", [242, 243], violations_cols),
    "48":  ("city", [244, 245], features_cols_city),
    "49":  ("city", [246, 247], junction_cols),
    "50":  ("city", [248, 249], traffic_control_cols),
}

TITLES = {
    "2": "Number of road accidents: 2021-2024", "3": "Persons killed: 2021-2024",
    "4": "Persons injured: 2021-2024", "5": "Fatal road accidents: 2021-2024",
    "6": "Severity of road accidents: 2021-2024", "7": "Type of road accidents 2024",
    "8": "Grievous and minor injured, all roads 2024", "9": "Accidents on National Highways",
    "10": "Killed on National Highways", "11": "Injured on National Highways",
    "12": "Fatal accidents on National Highways", "13": "Grievous/minor injured on National Highways",
    "13A": "NH accidents & deaths by NH agency", "13B": "NH accidents & deaths by road user and agency",
    "13C": "NH accidents & deaths by traffic violation and agency", "14": "Accidents on State Highways",
    "15": "Killed on State Highways", "16": "Injured on State Highways",
    "17": "Fatal accidents on State Highways", "18": "Grievous/minor injured on State Highways",
    "19": "Accidents, killed, injured on other roads", "20": "Type of collision",
    "21": "Road environment", "22": "Road features", "23": "Type of junction",
    "24": "Traffic control at junction", "25": "Weather condition", "26": "Type of impacting vehicle/object",
    "27": "Age of impacting vehicle", "28": "Load condition of vehicle",
    "29": "Killed by road-user category and sex",
    **{f"29{x}": f"Killed by victim category x impacting vehicle ({x})" for x in "abcdefghi"},
    "30": "Killed by age and sex", "31": "Drivers killed by age and sex",
    "32": "Passengers killed by age and sex", "33": "Pedestrians killed by age and sex",
    "34": "Share of registered motor vehicles 2019-2022", "35": "Type of traffic violation",
    "36": "Licence of drivers", "37": "Non-wearing of helmet", "38": "Non-wearing of seat belt",
    "39": "Urban and rural areas", "40": "Fatal accidents urban/rural", "41": "Month-wise",
    "42": "Time of occurrence", "43": "Change in accidents 2023-2024", "44": "Change in killed 2023-2024",
    "45": "Million-plus cities: weather", "46": "Million-plus cities: impacting vehicle",
    "47": "Million-plus cities: traffic violation", "48": "Million-plus cities: road features",
    "49": "Million-plus cities: junction type", "50": "Million-plus cities: traffic control",
}
