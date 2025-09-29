# SIAE Data Migration Project

## 📋 Overview

Production-ready system for converting SIAE (Italian Authors and Publishers Society) musical work data from Apache Parquet format to JSON schema for repertoire management systems.

The system processes complex hierarchical data where multiple records (contributors) are grouped by work code, maintaining data integrity and relationships according to precise mapping rules.

## 🚀 Quick Start

```bash
# Run the main mapping process
python mapping_finale.py

# The script will:
# 1. Load data from Parquet file (999 records)
# 2. Group records by WORK CODE (225 unique works)
# 3. Apply mapping transformations
# 4. Validate against ground truth
# 5. Save results to JSON output
```

## 📊 Current Results

| Metric | Value | Status |
|--------|-------|--------|
| **Total Records Processed** | 999 | ✅ |
| **Unique Works Identified** | 225 | ✅ |
| **Ground Truth Coverage** | 99.6% (225/226) | ✅ |
| **Total Contributors** | 999 | ✅ |
| **Average Contributors/Work** | 4.4 | ✅ |
| **ISWC Codes Mapped** | 48 | ✅ |

## 📁 Project Structure

```
traduzione_siada_sp/
│
├── 📘 mapping_finale.py              # Main production script
├── 📋 CLAUDE.md                      # Complete mapping specifications
├── 📄 README.md                      # This file
│
├── 📊 Input Data
│   ├── work_database_sample_1000.parquet     # Sample input (999 records)
│   └── WORK_DATABASE_Full_05_05_2025_def_head_1000.json  # Ground truth
│
└── 📤 Output Data
    ├── all_works_mapped.json         # Generated output
    └── opera_con schema Estero.json  # Target schema reference
```

## 🔄 Data Flow

```mermaid
graph LR
    A[Parquet File] --> B[Group by WORK CODE]
    B --> C[Map Work-Level Fields]
    B --> D[Map Contributor Fields]
    C --> E[Validate Structure]
    D --> E
    E --> F[JSON Output]
    E --> G[Compare Ground Truth]
```

## 🗂️ Data Mapping Overview

### Input Schema (Parquet - 18 columns)

| Column | Type | Usage |
|--------|------|-------|
| **WORK CODE** | String | Primary work identifier |
| **ISWC** | String | International Standard Work Code |
| **TITLE** | String | Work title |
| **WORK STATE** | String | Work status |
| **LAST NAME** | String | Contributor surname |
| **FIRST NAME** | String | Contributor first name |
| **ROLE** | String | Contributor role (EO/CO/AO) |
| **NAME NUMBER** | String | IPI number |
| **SIAE NUMBER** | Integer/String | Account number |
| **Sottoconto DEM** | String | Performance rights sub-account |
| **Sottoconto DRM** | String | Mechanical rights sub-account |
| **Dem** | String | Performance share (%) |
| **Drm** | String | Mechanical share (%) |

### Output Schema (JSON)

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

## 🛠️ Technical Requirements

### Dependencies
- **Python**: 3.8+
- **polars**: For efficient Parquet processing
- **Standard Library**: json, logging, collections, pathlib

### Installation
```bash
# Install required packages
pip install polars
```

## 🔧 Configuration

The script uses the following default configuration (can be modified in `mapping_finale.py`):

```python
class Config:
    PARQUET_FILE = "work_database_sample_1000.parquet"
    GROUND_TRUTH_FILE = "WORK_DATABASE_Full_05_05_2025_def_head_1000.json"
    OUTPUT_FILE = "all_works_mapped.json"
    LOG_LEVEL = "INFO"
```

## 📐 Key Mapping Rules

### Work-Level Mapping (from first record of each group)
- **WORK CODE** → WorkNumbers[0] with Type="WORK_CODE"
- **ISWC** → WorkNumbers[1] with Type="ISWC" (if present)
- **TITLE** → WorkNames[0] with Type="OT", LanguageCode="IT"
- **WORK STATE** → WorkTerritorySpecificInfo[0].WorkStatus

### Contributor-Level Mapping (each record)
- **FIRST NAME + LAST NAME** → Contributors[].FullName
- **ROLE** → Contributors[].Type (preserved as-is: EO, CO, AO)
- **NAME NUMBER** → Contributors[].IpiNumber
- **SIAE NUMBER** → Contributors[].AccountNumber
- **Sottoconto DEM/DRM** → Contributors[].Reference
- **Dem** → Contributors[].PerformingShare
- **Drm** → Contributors[].MechanicalShare

## 🔍 Data Processing Rules

### String Handling
- `"None"` (string) → converted to `null`
- Empty strings → preserved as empty
- Quote stripping from TITLE field

### Reference Field Logic
```
IF DEM == DRM: use single value
IF DEM != DRM: format as "DEM:<value>|DRM:<value>"
IF only one exists: use that value
```

### Decimal Format
- Italian format preserved (comma separator: "0,33333")
- No conversion to period or float

## 📈 Performance

| Operation | Time | Records/sec |
|-----------|------|-------------|
| Data Loading | ~0.1s | 10,000 |
| Mapping Process | ~0.2s | 5,000 |
| Validation | ~0.1s | - |
| JSON Output | ~0.1s | - |
| **Total** | **~0.5s** | **~2,000** |

## 🐛 Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| **FileNotFoundError** | Ensure all data files are in the project directory |
| **Missing polars** | Install with `pip install polars` |
| **Memory issues** | Use chunked processing for larger files |
| **Validation failures** | Check CLAUDE.md for exact mapping rules |

### Validation Checks

The script performs automatic validation:
1. ✅ Required fields presence (WorkNumbers, WorkNames, Contributors)
2. ✅ Contributor data integrity (Type, IpiNumber or AccountNumber)
3. ✅ Ground truth comparison
4. ✅ Coverage calculation

## 📝 Development Notes

### Code Architecture

```
mapping_finale.py
├── Config           # Configuration constants
├── WorkMapper       # Core mapping logic
├── DataHandler      # I/O operations
├── Validator        # Data validation
└── main()          # Orchestration
```

### Extension Points

- Add new validation rules in `Validator.validate_work()`
- Modify mapping logic in `WorkMapper.map_work()`
- Add new output formats in `DataHandler.save_results()`

## 📚 Documentation

- **CLAUDE.md**: Complete technical specification with detailed mapping rules
- **opera_con schema Estero.json**: Target JSON schema reference
- **This README**: High-level project overview and usage guide

## 🔐 Data Integrity

The system ensures:
- **Grouping Integrity**: All records with same WORK CODE stay together
- **Type Safety**: Automatic type conversion (int/string handling)
- **Null Handling**: Consistent null and "None" string processing
- **Validation**: Multi-level validation against ground truth

## 📊 Future Enhancements

- [ ] Support for full database (13GB file)
- [ ] Streaming processing for memory efficiency
- [ ] Additional export formats (CSV, Excel)
- [ ] REST API endpoint
- [ ] Real-time validation dashboard
- [ ] Batch processing with progress bar

## 📄 License

Internal use only - SIAE proprietary data

---

*Last updated: September 2025*
*Version: 1.0.0 (Production)*