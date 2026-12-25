import math

K_BY_SEX = {'male': 1.7, 'female': 1.1}


def compute_p(profile):
    if profile is None:
        return None
    try:
        height = float(profile['height_cm'])
        weight = float(profile['weight_kg'])
        k = K_BY_SEX.get(profile['sex'])
    except (TypeError, ValueError, KeyError, IndexError):
        return None
    if k is None or height <= 0 or weight <= 0:
        return None
    imt = weight / (height / 100.0) ** 2
    return imt * k


def round_to_2_5(value):
    return round(math.floor(value / 2.5 + 0.5) * 2.5, 1)


def working_weight(profile, done_count):
    p = compute_p(profile)
    if p is None:
        return None
    return round_to_2_5(p + 2.5 * (done_count or 0))

def day_weights(profile, split, day_index, done_count):
    if not split:
        return []
    days = split['days']
    if not 1 <= day_index <= len(days):
        return []
    kg = working_weight(profile, done_count)
    return [{'name': ex['name'], 'weight_kg': kg} for ex in days[day_index - 1]['exercises']]
