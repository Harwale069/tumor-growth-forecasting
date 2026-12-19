# Dataset provenance and reuse terms

## Breast xenograft workbook

The breast xenograft workbook used by `src/prep_data.py` is available from Mastri, Benzekry, and Ebos, “Pre- and post-surgical monitoring of experimental primary tumor growth and metastasis under neo-adjuvant treatment,” Zenodo record v2, DOI [10.5281/zenodo.10607753](https://doi.org/10.5281/zenodo.10607753).

The Zenodo record lists **Creative Commons Attribution 4.0 International (CC BY 4.0)**. The workbook is included in this repository at `data/ebos_data_breast.xlsx`. Its MD5 checksum (`5a7d5ada056ec2f4163cdcf2b2f0597f`) was verified against the Zenodo file record. Attribute the dataset authors, link to the licence, and indicate any changes.

Licence: https://creativecommons.org/licenses/by/4.0/\n\nSuggested attribution: Mastri, M.; Benzekry, S.; Ebos, J. M. L. (2024). *Pre- and post-surgical monitoring of experimental primary tumor growth and metastasis under neo-adjuvant treatment* (v2) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.10607753.

## PDXE / Xeva dataset

The second component used in earlier combined experiments was Xeva_PDXE, [Zenodo 10.5281/zenodo.19354439](https://doi.org/10.5281/zenodo.19354439). Its record description contains an academic data-use policy and citation instructions but does not clearly expose a reuse licence in the current Rights metadata. Consequently, the raw PDXE files and derived datasets containing those observations are **not** included here pending clarification from the depositor/rightsholder.

The record asks users to cite Gao et al. (2015), *Nature Medicine*, DOI 10.1038/nm.3954, and Mer et al. (2019), *Cancer Research*, DOI 10.1158/0008-5472.CAN-19-0349.

## Derived datasets

`breast_long.csv` is included. It contains 2,185 processed measurements from 221 mouse series across 8 experiment groups, derived from the included CC BY 4.0 breast workbook using `src/prep_data.py`.

The PDXE-only and combined row-level files `pdxe_long.csv`, `combined_long.csv`, and `combined2_long.csv` are not included because the latter historically incorporate the PDXE component. Recreate them only after obtaining the relevant source files and clarifying their terms.
