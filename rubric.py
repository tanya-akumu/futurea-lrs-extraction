"""The 18-attribute LRS-adapted FUTURE-AI rubric.

Single source of truth. Each entry is (id, principle, name, criterion_for_met).
The criterion is the plain-language condition for a score of 1.
"""

RUBRIC = [
    (1, "Fairness", "Reported data attributes",
     "The study reports the main descriptors of its data: patient sex and age, ethnicity, "
     "relevant clinical or risk characteristics, and the acquisition site or device class."),
    (2, "Fairness", "Subgroup performance check",
     "Performance is reported separately for at least one patient or site attribute "
     "(for example sex, age, ethnicity, or acquisition site)."),
    (3, "Universality", "Training-data representativeness",
     "The training data include a substantive share of data from the target low-resource "
     "population, not only data from higher-resource sources."),
    (4, "Universality", "External validation",
     "The model is evaluated on data held out from a separate source (a different site, cohort, "
     "or time period), not only an internal split or cross-validation. Same-country external data qualify."),
    (5, "Universality", "Local adaptation",
     "The model is recalibrated or fine-tuned on local data, with before-and-after performance "
     "reported where applicable."),
    (6, "Traceability", "Method transparency",
     "The architecture, key training settings (optimiser, learning rate, epochs), and training "
     "procedure are reported in enough detail to reproduce the work."),
    (7, "Traceability", "Data and ethics reporting",
     "The data source, acquisition procedure, ethics or institutional approval, and consent are reported."),
    (8, "Traceability", "Open release",
     "A working public link is provided to the code, trained weights, or dataset. "
     "'Available on request' does not qualify."),
    (9, "Usability", "End-user identified",
     "The study names the people who would operate the system (community health worker, nurse, "
     "primary-care clinician, sonographer, radiologist, and similar)."),
    (10, "Usability", "End-user involved",
     "Those users took part in the design, data collection, or evaluation, not only as the intended audience."),
    (11, "Usability", "Intended use specified",
     "The study states the clinical task and the deployment setting in operational terms: "
     "care level, site, equipment, and user role."),
    (12, "Usability", "Use tested in context",
     "The system was tried with intended users or under field conditions, beyond evaluation on a "
     "fixed retrospective dataset."),
    (13, "Usability", "Addresses an unmet need",
     "The study links its task to a documented health priority or unmet clinical need in the "
     "low-resource setting."),
    (14, "Robustness", "Real-world variation tested",
     "Performance is examined under at least one realistic source of variation: device, operator, "
     "acquisition condition, image quality, or artefact."),
    (15, "Explainability", "Explanation provided",
     "An explainability or interpretability method is applied to the model output and shown for example cases."),
    (16, "Explainability", "Explanation checked with users",
     "The explanation is evaluated with the intended end-user, not only displayed to the reader."),
    (17, "General", "Computational viability",
     "The study shows the system can run within the compute, hardware, or cost limits of the setting: "
     "an efficient backbone chosen deliberately, a reported parameter or FLOP budget, a compression "
     "step, or named deployment hardware with its inference cost."),
    (18, "General", "Local involvement",
     "There is concrete evidence of local participation: a local clinical or community partnership for "
     "data, evaluation, or deployment; an end-user from the setting taking part; or a documented local "
     "data-governance or sustainability arrangement. Authorship affiliation or ethics approval alone does not qualify."),
]

ATTR_IDS = [r[0] for r in RUBRIC]
