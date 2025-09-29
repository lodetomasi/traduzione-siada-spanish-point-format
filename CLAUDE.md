# CLAUDE.md - Technical Specification

This file provides guidance to Claude Code (claude.ai/code) when working with the SIAE data migration project.

---

## 🎯 Project Mission

Convert SIAE (Italian Authors and Publishers Society) musical work data from Apache Parquet format to JSON schema for repertoire management systems, maintaining 100% data integrity and relationships.

---

## ⚡ Quick Reference

### Core Commands

```bash
# Main mapping script (production)
python mapping_finale.py

# For large files with memory optimization (future use)
python convert_large_to_parquet.py <input_file> [output_file] --delimiter=';' --chunksize=50000

# Utility scripts (if needed)
python test_mapping_completo.py  # Test single record
python mostra_colonne.py          # Display Parquet columns
```

### Critical Files

| File | Size | Description |
|------|------|-------------|
| `WORK_DATABASE_Full_05_05_2025_def_with_pseudonyms.parquet` | 842MB | Full production database |
| `work_database_sample_1000.parquet` | 31KB | Sample data (999 records, 225 works) |
| `opera_con schema Estero.json` | 16KB | Target JSON schema template |

---

## 📊 Data Model Overview

### Conceptual Structure

```
PARQUET INPUT (Flat Structure)
├── Multiple records with same WORK CODE
├── Each record = 1 contributor
└── First record contains work-level data

                ↓ GROUPING ↓

JSON OUTPUT (Hierarchical Structure)
├── Work Level (from first record)
│   ├── WorkNumbers[]
│   ├── WorkNames[]
│   └── WorkTerritorySpecificInfo[]
└── Contributor Level (all records)
    └── Contributors[]
```

---

## 🔄 PRECISE MAPPING SPECIFICATION

### 1️⃣ Work-Level Fields
*Extracted from the FIRST record of each WORK CODE group*

| Source Field | Target Path | Transformation Rule | Example |
|-------------|-------------|-------------------|---------|
| `WORK CODE` | `WorkNumbers[0]` | Create object: `{Number: value, Type: "WORK_CODE"}` | "00000050900" |
| `ISWC` | `WorkNumbers[1]` | IF not null/empty: `{Number: value, Type: "ISWC"}` | "T0050605236" |
| `TITLE` | `WorkNames[0]` | Strip quotes, create: `{Name: value, Type: "OT", LanguageCode: "IT"}` | "FESTA SULL'AIA" |
| `WORK STATE` | `WorkTerritorySpecificInfo[0].WorkStatus` | IF "None" string → null, else map directly | null |

### 2️⃣ Contributor-Level Fields
*Each record in the group becomes one contributor*

| Source Field | Target Path | Transformation Rule |
|-------------|-------------|-------------------|
| `FIRST NAME` + `LAST NAME` | `Contributors[].FullName` | **Concatenation Logic:**<br>• Both exist: `"<FIRST> <LAST>"`<br>• Only LAST: use LAST<br>• Only FIRST: use FIRST<br>• "None" string: treat as empty<br>• null: treat as empty |
| `ROLE` | `Contributors[].Type` | Direct mapping - NO transformation<br>Keep original: EO, CO, AO, AR, etc. |
| `NAME NUMBER` | `Contributors[].IpiNumber` | Convert to string if not null |
| `SIAE NUMBER` | `Contributors[].AccountNumber` | Always convert to string<br>Handle both int and string types |
| `Sottoconto DEM` + `Sottoconto DRM` | `Contributors[].Reference` | **Reference Logic:**<br>• IF DEM == DRM: use single value<br>• IF DEM ≠ DRM: `"DEM:<val>\|DRM:<val>"`<br>• IF only one exists: use that value |
| `Dem` | `Contributors[].PerformingShare` | Keep as string with comma decimal<br>Example: "0,33333" |
| `Drm` | `Contributors[].MechanicalShare` | Keep as string with comma decimal<br>Example: "0,3" |

### 3️⃣ Ignored Fields
These fields are NOT mapped to the output:

- `TYPE` - Not required in target schema
- `FLAG PUBLIC DOMAIN` - Not present in target
- `Conto DEM` - Not used
- `Conto DRM` - Not used
- `Dem fraction` - Not used

---

## 🔧 Data Type Handling Rules

### Type Conversions

| Field | Source Type | Target Type | Rule |
|-------|------------|-------------|------|
| `SIAE NUMBER` | int OR string | string | Always stringify |
| `NAME NUMBER` | any | string | Always stringify |
| `Sottoconto DEM/DRM` | int OR string | string | Always stringify |
| `Conto DEM/DRM` | int OR string | string | Always stringify |

### Null Value Handling

| Input Value | Output Value | Context |
|------------|--------------|---------|
| `"None"` (string) | `null` | All fields |
| `""` (empty string) | `""` | Keep as empty |
| `null` | `null` | Keep as null |
| `undefined` | `null` | Treat as null |

### Decimal Numbers

⚠️ **CRITICAL**: Preserve Italian decimal format
- ✅ CORRECT: `"0,33333"` (comma separator)
- ❌ WRONG: `"0.33333"` (period separator)
- ❌ WRONG: `0.33333` (float type)

---

## ✅ Validation Requirements

### Mandatory Validations

1. **Work Identification**
   - Every work MUST have at least one WorkNumber
   - Typically contains WORK_CODE, optionally ISWC

2. **Work Title**
   - Every work MUST have at least one WorkName
   - Type must be "OT" with LanguageCode "IT"

3. **Contributors**
   - Every contributor MUST have:
     - `Type` (from ROLE field)
     - Either `IpiNumber` OR `AccountNumber` (at least one required)

4. **Share Validation**
   - Sum of all PerformingShares should ≈ 100%
   - Sum of all MechanicalShares should ≈ 100%

### Data Integrity Rules

- **Grouping**: All records with same WORK CODE must stay together
- **Order**: First record provides work-level data
- **Completeness**: Every record becomes a contributor
- **Traceability**: Preserve original SIAE codes

---

## 💻 Implementation Pseudocode

```python
def process_all_works(parquet_file):
    # Load all records
    df = load_parquet(parquet_file)

    # Group by WORK CODE
    grouped = df.group_by('WORK CODE')

    results = {}
    for work_code, records in grouped:
        # Work-level mapping (from first record)
        first = records[0]
        work = {
            'WorkNumbers': map_work_numbers(first),
            'WorkNames': map_work_names(first),
            'WorkTerritorySpecificInfo': map_territory(first),
            'Contributors': []
        }

        # Contributor-level mapping (all records)
        for record in records:
            contributor = map_contributor(record)
            work['Contributors'].append(contributor)

        results[work_code] = work

    return results
```

---

## 📋 Complete Example

### Input (2 records, same work):

```json
[
  {
    "WORK CODE": "00000050900",
    "ISWC": "T0050605236",
    "TITLE": "\"FESTA SULL'AIA\"",
    "WORK STATE": "None",
    "LAST NAME": "'CASA DELL'ORGANETTO' DI CIARCELLUTI MAU",
    "FIRST NAME": null,
    "ROLE": "EO",
    "NAME NUMBER": "198236827",
    "SIAE NUMBER": 114649,
    "Sottoconto DEM": "04",
    "Sottoconto DRM": "04",
    "Dem": "0,33333",
    "Drm": "0,3"
  },
  {
    "WORK CODE": "00000050900",
    "ISWC": "T0050605236",
    "TITLE": "\"FESTA SULL'AIA\"",
    "WORK STATE": "None",
    "LAST NAME": "CIARCELLUTI",
    "FIRST NAME": "MAURO",
    "ROLE": "CO",
    "NAME NUMBER": "158842735",
    "SIAE NUMBER": 79845,
    "Sottoconto DEM": "03",
    "Sottoconto DRM": "03",
    "Dem": "0,66667",
    "Drm": "0,7"
  }
]
```

### Output:

```json
{
  "WorkNumbers": [
    {"Number": "00000050900", "Type": "WORK_CODE"},
    {"Number": "T0050605236", "Type": "ISWC"}
  ],
  "WorkNames": [
    {"Name": "FESTA SULL'AIA", "Type": "OT", "LanguageCode": "IT"}
  ],
  "Contributors": [
    {
      "FullName": "'CASA DELL'ORGANETTO' DI CIARCELLUTI MAU",
      "Type": "EO",
      "IpiNumber": "198236827",
      "AccountNumber": "114649",
      "Reference": "04",
      "PerformingShare": "0,33333",
      "MechanicalShare": "0,3"
    },
    {
      "FullName": "MAURO CIARCELLUTI",
      "Type": "CO",
      "IpiNumber": "158842735",
      "AccountNumber": "79845",
      "Reference": "03",
      "PerformingShare": "0,66667",
      "MechanicalShare": "0,7"
    }
  ],
  "WorkTerritorySpecificInfo": [
    {"WorkStatus": null}
  ]
}
```

---

## ⚠️ Common Pitfalls to Avoid

### DO NOT:
- ❌ Invent mappings not specified here
- ❌ Add default values unless explicitly stated
- ❌ Transform ROLE values (keep EO, CO, AO as-is)
- ❌ Change decimal comma to period
- ❌ Convert share percentages to numbers
- ❌ Skip records within a work group
- ❌ Assume field presence (always check for null/empty)

### ALWAYS:
- ✅ Group by WORK CODE before processing
- ✅ Use first record for work-level data
- ✅ Process ALL records as contributors
- ✅ Validate output against schema
- ✅ Preserve original data types where specified
- ✅ Handle "None" string as null
- ✅ Test with sample data before full processing

---

## 🚀 Performance Considerations

### Memory Management
- **Small files** (<1GB): Load entirely into memory
- **Large files** (>1GB): Use chunked processing
- **Critical file** (13GB): Requires streaming approach

### Optimization Tips
1. Use `polars` instead of `pandas` for better performance
2. Process in batches of 10,000 records for large files
3. Use dictionary for O(1) lookups when grouping
4. Pre-compile regex patterns if doing text processing

---

## 📊 Expected Statistics

For the sample dataset (`work_database_sample_1000.parquet`):

| Metric | Expected Value |
|--------|---------------|
| Total Records | 999 |
| Unique Works | 225 |
| Ground Truth Works | 226 |
| Coverage | 99.6% |
| Average Contributors/Work | 4.4 |
| Works with ISWC | ~48 |

---

## 🔍 Testing Checklist

Before considering the mapping complete:

- [ ] All 225 works are mapped
- [ ] Total of 999 contributors processed
- [ ] Coverage ≥ 99% against ground truth
- [ ] No validation errors in sample works
- [ ] Output JSON is valid and well-formed
- [ ] Decimal commas preserved (Italian format)
- [ ] All ROLE values unchanged
- [ ] Reference field correctly formatted
- [ ] "None" strings converted to null

---

## 📝 Important Reminders for Claude Code

1. **This is production code** - accuracy is critical
2. **DO NOT create new files** unless absolutely necessary
3. **ALWAYS edit existing files** rather than creating duplicates
4. **NEVER add emojis** to code or data files
5. **Test changes** with sample data before full processing
6. **Preserve all original information** - don't lose data
7. **Follow the exact mapping** - no creative interpretations

---

*Last Updated: September 2025*
*Specification Version: 2.0*