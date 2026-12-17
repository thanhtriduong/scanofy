"""Beam inference over heading probabilities; soft jump costs preserve missing ancestors."""
import math


def decode(probabilities, classes, jump_cost=0.8, beam_size=32):
    if beam_size < 1 or jump_cost < 0:
        raise ValueError("Invalid decoder configuration")
    if len(set(classes)) != len(classes) or not classes or any(type(c) is not int or c < 0 for c in classes):
        raise ValueError("Classes must be unique non-negative integer levels")
    # (score, active hierarchy levels, prediction path). Level zero means non-section.
    beam = [(0.0, (), ())]
    for row in probabilities:
        if len(row) != len(classes) or any(not math.isfinite(float(p)) or p < 0 or p > 1 for p in row):
            raise ValueError("Invalid probability vector")
        if not math.isclose(sum(row), 1, abs_tol=1e-5):
            raise ValueError("Probabilities must sum to one")
        candidates = {}
        for score, stack, path in beam:
            for probability, level in zip(row, classes):
                if level == 0:
                    active, penalty = stack, 0
                else:
                    parent = tuple(x for x in stack if x < level)
                    previous = parent[-1] if parent else 0
                    penalty = jump_cost * max(0, level - previous - 1)
                    active = parent + (level,)
                proposed = (score + math.log(max(float(probability), 1e-12)) - penalty, active, path + (level,))
                if active not in candidates or proposed[0] > candidates[active][0]:
                    candidates[active] = proposed
        beam = sorted(candidates.values(), key=lambda item: (-item[0], item[2]))[:beam_size]
    return list(beam[0][2])


def parents(sequence):
    stack, result = [], {}
    for key, level in sequence:
        if level <= 0:
            continue
        while stack and stack[-1][1] >= level:
            stack.pop()
        result[key] = stack[-1][0] if stack else None
        stack.append((key, level))
    return result
