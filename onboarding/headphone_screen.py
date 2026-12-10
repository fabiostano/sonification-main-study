from itertools import permutations
from random import Random

QUIETEST_BY_CLIP = tuple(order.index('quiet') + 1
                         for order in permutations(('quiet', 'same', 'opposite')))
TRIAL_COUNT = 4


def trial_order(participant):
    return Random(participant.code).sample(range(1, len(QUIETEST_BY_CLIP) + 1), TRIAL_COUNT)


def correct_answers(order):
    return ''.join(str(QUIETEST_BY_CLIP[clip - 1]) for clip in order)


def huggins_order(participant, round_number=1):
    seed = f'huggins:{participant.code}' if round_number == 1 else f'huggins-2:{participant.code}'
    first = 3 * (round_number - 1) + 1
    return Random(seed).sample(range(first, first + 3), 3)
