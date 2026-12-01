
# ============================================================
# PROFILE DISTRIBUTION - HSG CONNECT
# ============================================================
# This file defines how the 2,000 synthetic student profiles
# are distributed across the different HSG study programmes.
#
# The distribution is based on the student statistics
# provided for HSG.
#
# Percentages are stored separately for each study level.
# The profile generator will use these values later.
# ============================================================

from decimal import Decimal, ROUND_FLOOR

# ------------------------------------------------------------
# 1. DEFINE THE TOTAL NUMBER OF PROFILES
# ------------------------------------------------------------

TOTAL_PROFILES = 2000


# ------------------------------------------------------------
# 2. DEFINE THE NUMBER OF PROFILES PER STUDY LEVEL
# ------------------------------------------------------------

STUDY_LEVEL_COUNTS = {
    "Assessment": 506,
    "Bachelor": 688,
    "Master": 806
}


# ------------------------------------------------------------
# 3. DEFINE ASSESSMENT DISTRIBUTION
# ------------------------------------------------------------
# The remaining 6.5% are assigned to Computer Science.

ASSESSMENT_DISTRIBUTION = {
    "ASSESSMENT-ES": 72.5,
    "ASSESSMENT-IA": 8.0,
    "ASSESSMENT-LAW": 13.0,
    "ASSESSMENT-CS": 6.5
}


# ------------------------------------------------------------
# 4. DEFINE BACHELOR DISTRIBUTION
# ------------------------------------------------------------
# The missing 5.6 percentage points are added to
# the largest programme, Business Administration.

BACHELOR_DISTRIBUTION = {
    "BBWL": 68.1,
    "BVWL": 10.0,
    "BIA": 7.9,
    "BLE": 7.7,
    "BLaw": 5.5,
    "BCS": 0.8
}


# ------------------------------------------------------------
# 5. DEFINE MASTER DISTRIBUTION
# ------------------------------------------------------------
# The missing 9 percentage points are added to
# the largest programme, Accounting and Corporate Finance.

MASTER_DISTRIBUTION = {
    "MACFin": 29.6,
    "MBI": 12.5,
    "MGM": 11.4,
    "MBF": 10.7,
    "MiMM": 5.5,
    "MIA": 4.7,
    "MLE": 4.6,
    "SIM": 4.6,
    "MLaw": 3.9,
    "MEcon": 3.4,
    "JMM": 2.8,
    "MiQE/F": 2.2,
    "MCS": 2.1,
    "MIL": 2.0
}


# ------------------------------------------------------------
# 6. GROUP ALL DISTRIBUTIONS TOGETHER
# ------------------------------------------------------------
# This makes it easier for the profile generator to access
# the correct distribution for each study level.

PROGRAMME_DISTRIBUTIONS = {
    "Assessment": ASSESSMENT_DISTRIBUTION,
    "Bachelor": BACHELOR_DISTRIBUTION,
    "Master": MASTER_DISTRIBUTION
}



# ------------------------------------------------------------
# 7. CALCULATE EXACT PROFILE COUNTS
# ------------------------------------------------------------
# This function converts percentages into whole profile counts.
#
# It uses the largest remainder method:
# 1. Calculate the exact number of profiles for each programme.
# 2. Round every number down to a whole number.
# 3. Distribute the remaining profiles to the programmes
#    with the largest decimal remainders.
#
# This guarantees that the total number of profiles is exact.

def calculate_profile_counts(total_count, distribution):

    # Check that all percentages add up to exactly 100%.
    total_percentage = sum(
        Decimal(str(percentage))
        for percentage in distribution.values()
    )

    if total_percentage != Decimal("100.0"):
        raise ValueError(
            f"Programme percentages must add up to 100%, "
            f"but they add up to {total_percentage}%."
        )

    # Calculate the exact number of profiles for each programme.
    exact_counts = {
        programme_code: (
            Decimal(total_count)
            * Decimal(str(percentage))
            / Decimal("100")
        )
        for programme_code, percentage in distribution.items()
    }

    # Round every result down to a whole number.
    profile_counts = {
        programme_code: int(
            exact_count.to_integral_value(rounding=ROUND_FLOOR)
        )
        for programme_code, exact_count in exact_counts.items()
    }

    # Calculate how many profiles are still missing.
    remaining_profiles = (
        total_count - sum(profile_counts.values())
    )

    # Calculate the decimal remainder for each programme.
    remainders = {
        programme_code: exact_count - profile_counts[programme_code]
        for programme_code, exact_count in exact_counts.items()
    }

    # Sort programmes by their decimal remainder.
    # Programmes with larger remainders receive extra profiles first.
    sorted_programmes = sorted(
        remainders,
        key=remainders.get,
        reverse=True
    )

    # Distribute the remaining profiles.
    for programme_code in sorted_programmes[:remaining_profiles]:
        profile_counts[programme_code] += 1

    return profile_counts


# ------------------------------------------------------------
# 8. CALCULATE ALL PROGRAMME PROFILE COUNTS
# ------------------------------------------------------------

ASSESSMENT_COUNTS = calculate_profile_counts(
    STUDY_LEVEL_COUNTS["Assessment"],
    ASSESSMENT_DISTRIBUTION
)

BACHELOR_COUNTS = calculate_profile_counts(
    STUDY_LEVEL_COUNTS["Bachelor"],
    BACHELOR_DISTRIBUTION
)

MASTER_COUNTS = calculate_profile_counts(
    STUDY_LEVEL_COUNTS["Master"],
    MASTER_DISTRIBUTION
)


# ------------------------------------------------------------
# 9. CHECK THE TOTAL NUMBER OF PROFILES
# ------------------------------------------------------------

assert sum(STUDY_LEVEL_COUNTS.values()) == TOTAL_PROFILES

assert sum(ASSESSMENT_COUNTS.values()) == STUDY_LEVEL_COUNTS["Assessment"]
assert sum(BACHELOR_COUNTS.values()) == STUDY_LEVEL_COUNTS["Bachelor"]
assert sum(MASTER_COUNTS.values()) == STUDY_LEVEL_COUNTS["Master"]


# ------------------------------------------------------------
# 10. DISPLAY THE RESULTS
# ------------------------------------------------------------

if __name__ == "__main__":

    print("HSG CONNECT - PROFILE DISTRIBUTION")
    print("----------------------------------------")

    for study_level, counts in [
        ("Assessment", ASSESSMENT_COUNTS),
        ("Bachelor", BACHELOR_COUNTS),
        ("Master", MASTER_COUNTS)
    ]:

        print(f"\n{study_level}: {STUDY_LEVEL_COUNTS[study_level]} profiles")

        for programme_code, count in counts.items():
            print(f"{programme_code}: {count}")

    print("\n----------------------------------------")
    print(f"TOTAL PROFILES: {TOTAL_PROFILES}")

