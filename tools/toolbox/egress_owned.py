"""The owned_local flavour of internal_lab mode (see egress.py).

internal_lab runs a tool against ONE labelled container on an internal run network. Two kinds of
approval are allowed:
  - the synthetic lab: a placeholder approval, data class synthetic, container label csbc.lab=synthetic;
  - owned_local: a local app the owner owns, a real approval, data class synthetic, public or
    internal (never confidential or restricted), container labels csbc.owned=<its own name> and
    csbc.data_class=<the approved class>. The label names the container itself, so a label copied
    onto another container does not match.
The run network, its exact membership and the lab host name rules are the same for both."""

SYNTHETIC_LABEL = ("csbc.lab", "synthetic")
OWNED_LABEL_KEY = "csbc.owned"
DATA_CLASS_LABEL_KEY = "csbc.data_class"
OWNED_DATA_CLASSES = ("synthetic", "public", "internal")
SYNTHETIC_ONLY_ERROR = "internal_lab: the approval data class must be synthetic"
OWNED_CLASS_ERROR = "internal_lab: owned_local needs data class synthetic, public or internal"


def data_class_error(scope):
    """The refusal text for this approval's data class, or None when it is allowed."""
    if scope.placeholder is True:
        return None if scope.data_class == "synthetic" else SYNTHETIC_ONLY_ERROR
    return None if scope.data_class in OWNED_DATA_CLASSES else OWNED_CLASS_ERROR


def expected_lab_labels(scope, lab_container):
    """The (key, value) labels the lab container must carry for this approval."""
    if scope.placeholder is True:
        return (SYNTHETIC_LABEL,)
    return ((OWNED_LABEL_KEY, lab_container), (DATA_CLASS_LABEL_KEY, scope.data_class))


def missing_label(labels, expected):
    """The first expected 'key=value' the container does not carry, or None."""
    if not isinstance(labels, dict):
        return "=".join(expected[0])
    return next(("=".join(pair) for pair in expected if labels.get(pair[0]) != pair[1]), None)
