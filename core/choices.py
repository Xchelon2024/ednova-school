from django.db import models


class GenderChoices(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"


class TermChoices(models.TextChoices):
    FIRST = "FIRST", "First Term"
    SECOND = "SECOND", "Second Term"
    THIRD = "THIRD", "Third Term"





class SubjectCategory(models.TextChoices):
    CORE = "CORE", "Core"
    SCIENCE = "SCIENCE", "Science"
    COMMERCIAL = "COMMERCIAL", "Commercial"
    ARTS = "ARTS", "Arts"
    ELECTIVE = "ELECTIVE", "Elective"


class GuardianRelationshipChoices(models.TextChoices):
    FATHER = "FATHER", "Father"
    MOTHER = "MOTHER", "Mother"
    GUARDIAN = "GUARDIAN", "Guardian"
    UNCLE = "UNCLE", "Uncle"
    AUNT = "AUNT", "Aunt"
    BROTHER = "BROTHER", "Brother"
    SISTER = "SISTER", "Sister"
    GRANDPARENT = "GRANDPARENT", "Grandparent"
    OTHER = "OTHER", "Other"


class BloodGroupChoices(models.TextChoices):
    A_POSITIVE = "A+", "A+"
    A_NEGATIVE = "A-", "A-"
    B_POSITIVE = "B+", "B+"
    B_NEGATIVE = "B-", "B-"
    AB_POSITIVE = "AB+", "AB+"
    AB_NEGATIVE = "AB-", "AB-"
    O_POSITIVE = "O+", "O+"
    O_NEGATIVE = "O-", "O-"


class GenotypeChoices(models.TextChoices):
    AA = "AA", "AA"
    AS = "AS", "AS"
    AC = "AC", "AC"
    SS = "SS", "SS"
    SC = "SC", "SC"
    CC = "CC", "CC"
    UNKNOWN = "UNKNOWN", "Unknown"


class ReligionChoices(models.TextChoices):
    CHRISTIANITY = "CHRISTIANITY", "Christianity"
    ISLAM = "ISLAM", "Islam"
    TRADITIONAL = "TRADITIONAL", "Traditional"
    OTHER = "OTHER", "Other"