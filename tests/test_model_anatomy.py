# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from core.model.anatomy import (LANDMARKS, ToothId, landmark_name,
                                 split_landmark_name)


@pytest.mark.parametrize("name, arch, side, pos, dec, typ", [
    ("UR6", "upper", "right", 6, False, "molar"),
    ("ll3", "lower", "left", 3, False, "canine"),
    ("UL4", "upper", "left", 4, False, "premolar"),
    ("LR1", "lower", "right", 1, False, "incisor"),
    ("ULE", "upper", "left", 5, True, "molar"),
    ("LRC", "lower", "right", 3, True, "canine"),
])
def test_parse(name, arch, side, pos, dec, typ):
    t = ToothId.parse(name)
    assert (t.arch, t.side, t.position, t.deciduous, t.tooth_type) == (arch, side, pos, dec, typ)
    assert t.name == name.upper()


def test_supernumerary():
    t = ToothId.parse("UR2S")
    assert t.supernumerary and t.name == "UR2S" and t.fdi is None


@pytest.mark.parametrize("name, fdi", [
    ("UR6", 16), ("UL1", 21), ("LL3", 33), ("LR7", 47),
    ("URE", 55), ("ULA", 61), ("LLD", 74), ("LRB", 82),
])
def test_fdi_both_ways(name, fdi):
    assert ToothId.parse(name).fdi == fdi
    assert ToothId.from_fdi(fdi).name == name
    assert ToothId.parse(str(fdi)).name == name


@pytest.mark.parametrize("bad", ["UR9", "XR6", "URF", "UR", "UR66", "19", "96", ""])
def test_invalid_names(bad):
    with pytest.raises(ValueError):
        ToothId.parse(bad)


def test_tooth_id_is_a_dict_key():
    d = {ToothId.parse("UR6"): 1}
    assert d[ToothId.parse("ur6")] == 1


def test_landmark_name_round_trip():
    assert landmark_name("UR6", "mesial") == "UR6_mesial"
    tooth, lm = split_landmark_name("UR6_mesiobuccal_cusp")
    assert tooth.name == "UR6" and lm == "mesiobuccal_cusp"


@pytest.mark.parametrize("not_landmark", [
    "UpperBase", "UR6_mesial.001", "UR6mesial", "ur6m", "UR6_Mesial", "occlusalplane.anterior",
])
def test_split_rejects_other_names(not_landmark):
    assert split_landmark_name(not_landmark) is None


def test_landmark_name_rejects_bad_spelling():
    with pytest.raises(ValueError):
        landmark_name("UR6", "Mesial")


def test_every_type_has_contact_points():
    for typ, names in LANDMARKS.items():
        assert "mesial" in names and "distal" in names, typ
