from itertools import combinations
from typing import List, Tuple, Set

def generate_drug_pairs(medications: Set[str]) -> List[Tuple[str, str]]:
    """
    Generate unique unordered drug pairs.
    """
    return list(combinations(sorted(medications), 2))