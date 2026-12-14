from edunavigator.normalize import normalize, tokens_for_matching, variant_count


def test_dictionary_has_at_least_150_variants():
    assert variant_count() >= 150


def test_samajh_variants_collapse():
    for v in ["samjh", "samaj", "smjh", "smajh"]:
        assert normalize(f"mujhe {v} nahi aata").normalized.split()[1] == "samajh"


def test_multiword_variant_longest_match():
    r = normalize("smjh nai aa rha")
    assert r.normalized.startswith("samajh nahi")
    assert ("smjh nai", "samajh nahi") in r.replacements


def test_domain_terms():
    r = normalize("Mjhe dakter ya engeneer banna hai, pre med lun ya ics?")
    assert "mujhe" in r.normalized
    assert "injinear" in r.normalized
    assert "pre medical" in r.normalized


def test_repeated_letters_squashed():
    assert normalize("achaaaa").normalized == "achaa" or normalize("achaaaa").normalized == "acha"


def test_english_untouched():
    text = "I like maths and physics a lot."
    r = normalize(text)
    assert r.normalized == "i like maths and physics a lot."
    assert r.language_guess == "en"


def test_language_guess_roman_urdu():
    assert normalize("mujhe kya karna chahiye, samajh nahi aa raha").language_guess == "ur_roman"


def test_tokens_for_matching_strips_punctuation():
    assert tokens_for_matching("Kompyuter!") == ["computer"]
