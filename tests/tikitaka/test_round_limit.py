import pytest

from tikitaka.config import ConfigError, validate_job


def test_accepts_twelve_rounds_per_milestone(job_raw):
    job_raw["max_iterations"] = 12
    job_raw["milestones"] = ["draft", "revision"]

    assert validate_job(job_raw).max_iterations == 12


@pytest.mark.parametrize("limit", [13, 12.5])
def test_rejects_round_limit_above_twelve(job_raw, limit):
    job_raw["max_iterations"] = limit

    with pytest.raises(ConfigError) as exc:
        validate_job(job_raw)

    assert str(exc.value) == (
        "max_iterations must be at most 12 per milestone loop "
        "(12 is the maximum tikitaka)"
    )


def test_round_limit_defaults_to_three(job_raw):
    del job_raw["max_iterations"]

    assert validate_job(job_raw).max_iterations == 3
