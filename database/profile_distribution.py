# ############################################################
# This file defines how the 2'000 synthetic student profiles are distributed across the different HSG study programmes.
#
# The distribution is based on HSG student statistics.
# It determines how many profiles are generated for each programme within 
# the Assessment, Bachelor and Master levels.
#
# Percentages are stored separately for each study level.
# The profile generator will use these values later.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# Docstrings added with Claude (Anthropic) on 10 December 2026, based on our own comments.
#
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me work out how many
#   students should be in each study programme. Meaning it helped me translate the student
#   statistics and programme percentages into exact numbers of
#   student profiles for our database of 2'000 students.
# My contribution: Researched the HSG student statistics and
#   defined the distribution across the different study programmes.
# What it does: Calculates how many fictional students belong
#   to each programme. It makes sure that all 2,000 students
#   are assigned to a programme while ensuring that the totals add up.
# ----------------------------------------------------------------------

from decimal import Decimal, ROUND_FLOOR

# ------------------------------------------------------------
# 1. DEFINE THE TOTAL NUMBER OF PROFILES
# ------------------------------------------------------------
# The database will contain 2'000 synthetic student profiles.

TOTAL_PROFILES = 2000


# ------------------------------------------------------------
# 2. DEFINE THE NUMBER OF PROFILES PER STUDY LEVEL
# ------------------------------------------------------------
# These numbers determine how the 2,000 profiles are divided
# between Assessment, Bachelor and Master students

STUDY_LEVEL_COUNTS = {
    "Assessment": 506,
    "Bachelor": 688,
    "Master": 806
}


# ------------------------------------------------------------
# 3. DEFINE ASSESSMENT DISTRIBUTION
# ------------------------------------------------------------
# These percentages describe how Assessment students are
# distributed across the four Assessment programmes.
#
# The percentages add up to 100%.

ASSESSMENT_DISTRIBUTION = {
    "ASSESSMENT-ES": 72.5,  # Assessment in Economic Sciences
    "ASSESSMENT-IA": 8.0,   # Assessment in International Affairs
    "ASSESSMENT-LAW": 13.0, # Assessment in Law
    "ASSESSMENT-CS": 6.5    # Assessment in Computer Science
}

# ------------------------------------------------------------
# 4. DEFINE BACHELOR DISTRIBUTION
# ------------------------------------------------------------
# These percentages describe the distribution of Bachelor
# students across the different Bachelor programmes.


BACHELOR_DISTRIBUTION = {
    "BBWL": 68.1,   # Bachelor in Business Administration
    "BVWL": 10.0,   # Bachelor in Economics
    "BIA": 7.9,     # Bachelor in International Affairs
    "BLE": 7.7,     # Bachelor in Law and Economics
    "BLaw": 5.5,    # Bachelor in Law
    "BCS": 0.8      # Bachelor in Computer Science
}


# ------------------------------------------------------------
# 5. DEFINE MASTER DISTRIBUTION
# ------------------------------------------------------------
# These percentages describe the distribution of Master
# students across the different Master programmes.

MASTER_DISTRIBUTION = {
    "MACFin": 29.6, # Master in Accounting and Finance
    "MBI": 12.5,    # Master in Business Innovation
    "MGM": 11.4,    # Master in General Management
    "MBF": 10.7,    # Master in Banking and Finance
    "MiMM": 5.5,    # Master in Marketing Management
    "MIA": 4.7,     # Master in International Affairs
    "MLE": 4.6,     # Master in Law and Economics
    "SIM": 4.6,     # Master in Strategy and International Management
    "MLaw": 3.9,    # Master in Law
    "MEcon": 3.4,   # Master in Economics
    "JMM": 2.8,     # Joint Medical Master
    "MiQE/F": 2.2,  # Master in Quantitative Economics and Finance
    "MCS": 2.1,     # Master in Computer Science
    "MIL": 2.0      # Master in International Law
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
    """Turn percentages into whole profile counts that add up exactly (largest remainder method)."""

    # Check that all percentages add up to exactly 100%
    total_percentage = sum(
        Decimal(str(percentage))
        for percentage in distribution.values()
    )

    if total_percentage != Decimal("100.0"):
        raise ValueError(
            f"Programme percentages must add up to 100%, "
            f"but they add up to {total_percentage}%."
        )

    # Calculate the exact number of profiles for each programme
    exact_counts = {
        programme_code: (
            Decimal(total_count)
            * Decimal(str(percentage))
            / Decimal("100")
        )
        for programme_code, percentage in distribution.items()
    }

    # Round every result down to a whole number
    profile_counts = {
        programme_code: int(
            exact_count.to_integral_value(rounding=ROUND_FLOOR)
        )
        for programme_code, exact_count in exact_counts.items()
    }

    # Calculate how many profiles are still missing
    remaining_profiles = (
        total_count - sum(profile_counts.values())
    )

    # Calculate the decimal remainder for each programme
    remainders = {
        programme_code: exact_count - profile_counts[programme_code]
        for programme_code, exact_count in exact_counts.items()
    }

    # Sort programmes by their decimal remainder
    # Programmes with larger remainders receive extra profiles first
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
# These assertions verify that the calculated profile counts match the intended totals

assert sum(STUDY_LEVEL_COUNTS.values()) == TOTAL_PROFILES

assert sum(ASSESSMENT_COUNTS.values()) == STUDY_LEVEL_COUNTS["Assessment"]
assert sum(BACHELOR_COUNTS.values()) == STUDY_LEVEL_COUNTS["Bachelor"]
assert sum(MASTER_COUNTS.values()) == STUDY_LEVEL_COUNTS["Master"]


# ------------------------------------------------------------
# 10. DISPLAY THE RESULTS
# ------------------------------------------------------------
# This section runs only when this file is started directly.
# It prints the calculated number of profiles for every programme and the total number of profiles.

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

