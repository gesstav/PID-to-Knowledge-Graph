# QA report: pid_only

Generated 2026-11-25T19:08:16+00:00 by pid-to-kg 0.1.0.

**0 errors, 428 warnings, 62 info.**

Errors must be fixed in the page extraction files before the graph is trusted. Warnings are things to re-check on the drawing (the *Re-check* column names the tiles). Info items are for the record.

| Severity | Code | Count |
|---|---|---|
| warning | `component_not_connected` | 120 |
| warning | `duplicate_tag` | 14 |
| warning | `equipment_not_connected` | 264 |
| warning | `instrument_not_located` | 11 |
| warning | `loop_no_final_element` | 10 |
| warning | `name_conflict` | 7 |
| warning | `near_duplicate_tags` | 2 |
| info | `isolated_instrument` | 16 |
| info | `loop_no_sensor` | 9 |
| info | `loop_no_signals` | 10 |
| info | `non_isa_tag` | 1 |
| info | `unknown_kind` | 26 |

## Details

| Severity | Page | Code | Item | Message | Re-check |
|---|---|---|---|---|---|
| warning |  | `loop_no_final_element` | LOOP:F-213 | control loop F-213 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:F-235 | control loop F-235 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:F-238 | control loop F-238 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:F-251 | control loop F-251 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:F-272 | control loop F-272 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:F-31 | control loop F-31 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:P-270 | control loop P-270 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:P-32 | control loop P-32 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:T-013 | control loop T-013 has a controller but no final element |  |
| warning |  | `loop_no_final_element` | LOOP:T-020 | control loop T-020 has a controller but no final element |  |
| warning | 2 | `equipment_not_connected` | 03-P-313A/B | equipment 03-P-313A/B has no process connections |  |
| warning | 2 | `equipment_not_connected` | 03-P-314A/B | equipment 03-P-314A/B has no process connections |  |
| warning | 3 | `component_not_connected` | PSV-001 | component PSV-001 is not on any line (add it to a line 'path') |  |
| warning | 3 | `component_not_connected` | PSV-003 | component PSV-003 is not on any line (add it to a line 'path') |  |
| warning | 3 | `component_not_connected` | PSV-005B | component PSV-005B is not on any line (add it to a line 'path') |  |
| warning | 3 | `component_not_connected` | PSV-021 | component PSV-021 is not on any line (add it to a line 'path') |  |
| warning | 3 | `component_not_connected` | PSV-022 | component PSV-022 is not on any line (add it to a line 'path') |  |
| warning | 3 | `equipment_not_connected` | 32-P-001A | equipment 32-P-001A has no process connections |  |
| warning | 3 | `equipment_not_connected` | 32-P-001A/B | equipment 32-P-001A/B has no process connections |  |
| warning | 3 | `equipment_not_connected` | 32-P-001B | equipment 32-P-001B has no process connections |  |
| warning | 4 | `component_not_connected` | FV-004 | component FV-004 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00201 | component VE-00201 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00202 | component VE-00202 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00204 | component VE-00204 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00206 | component VE-00206 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00207 | component VE-00207 is not on any line (add it to a line 'path') |  |
| warning | 4 | `component_not_connected` | VE-00208 | component VE-00208 is not on any line (add it to a line 'path') |  |
| warning | 4 | `equipment_not_connected` | 32-C-001 | equipment 32-C-001 has no process connections |  |
| warning | 4 | `equipment_not_connected` | 32-P-002A/B | equipment 32-P-002A/B has no process connections |  |
| warning | 4 | `equipment_not_connected` | 32-P-003A/C | equipment 32-P-003A/C has no process connections |  |
| warning | 4 | `name_conflict` | 32-C-001 | '32-C-001' is described as 'column' on SHEET:222-32-50-002 and as '32-C-001 symbol' on SHEET:222-32-50-221 |  |
| warning | 5 | `component_not_connected` | MOV-009 | component MOV-009 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | PSV-006 | component PSV-006 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | PSV-007 | component PSV-007 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | PSV-008 | component PSV-008 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00304 | component VE-00304 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00306 | component VE-00306 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00309 | component VE-00309 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00310 | component VE-00310 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00311 | component VE-00311 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00312 | component VE-00312 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00313 | component VE-00313 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00314 | component VE-00314 is not on any line (add it to a line 'path') |  |
| warning | 5 | `component_not_connected` | VE-00320 | component VE-00320 is not on any line (add it to a line 'path') |  |
| warning | 5 | `equipment_not_connected` | 32-F-003A | equipment 32-F-003A has no process connections |  |
| warning | 5 | `equipment_not_connected` | 32-F-003B | equipment 32-F-003B has no process connections |  |
| warning | 5 | `equipment_not_connected` | 32-P-002A | equipment 32-P-002A has no process connections |  |
| warning | 5 | `equipment_not_connected` | 32-P-002B | equipment 32-P-002B has no process connections |  |
| warning | 5 | `equipment_not_connected` | 32-R-001 | equipment 32-R-001 has no process connections |  |
| warning | 5 | `equipment_not_connected` | 32-V-029 | equipment 32-V-029 has no process connections |  |
| warning | 5 | `name_conflict` | 32-R-001 | '32-R-001' is described as 'reactor' on SHEET:222-32-50-003 and as '32-R-001 symbol' on SHEET:222-32-50-201#P115 |  |
| warning | 5 | `name_conflict` | 32-R-001 | '32-R-001' is described as 'reactor' on SHEET:222-32-50-003 and as '32-R-001 symbol' on SHEET:222-32-50-221 |  |
| warning | 5 | `name_conflict` | 32-R-001 | '32-R-001' is described as 'reactor' on SHEET:222-32-50-003 and as '32-R-001 symbol' on SHEET:222-32-50-222 |  |
| warning | 7 | `component_not_connected` | PV-014 | component PV-014 is not on any line (add it to a line 'path') |  |
| warning | 7 | `component_not_connected` | XV-001 | component XV-001 is not on any line (add it to a line 'path') |  |
| warning | 7 | `component_not_connected` | XV-002 | component XV-002 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | HV-004 | component HV-004 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | LV-019 | component LV-019 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | MOV-003 | component MOV-003 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | MOV-005 | component MOV-005 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | PSV-011B | component PSV-011B is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | TV-028 | component TV-028 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | VE-00603 | component VE-00603 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | VE-00606 | component VE-00606 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | VE-00607 | component VE-00607 is not on any line (add it to a line 'path') |  |
| warning | 8 | `component_not_connected` | YE-14 | component YE-14 is not on any line (add it to a line 'path') |  |
| warning | 8 | `equipment_not_connected` | 32-H-001 | equipment 32-H-001 has no process connections |  |
| warning | 8 | `equipment_not_connected` | 32-P-0078/B | equipment 32-P-0078/B has no process connections |  |
| warning | 8 | `equipment_not_connected` | 32-R-002 | equipment 32-R-002 has no process connections |  |
| warning | 8 | `name_conflict` | 32-H-001 | '32-H-001' is described as 'heater' on SHEET:222-32-50-006 and as '32-H-001 symbol' on SHEET:222-32-50-202 |  |
| warning | 8 | `name_conflict` | 32-R-002 | '32-R-002' is described as 'reactor' on SHEET:222-32-50-006 and as '32-R-002 symbol' on SHEET:222-32-50-221 |  |
| warning | 8 | `name_conflict` | 32-R-002 | '32-R-002' is described as 'reactor' on SHEET:222-32-50-006 and as '32-R-002 symbol' on SHEET:222-32-50-222 |  |
| warning | 9 | `equipment_not_connected` | 32-R-001N | equipment 32-R-001N has no process connections |  |
| warning | 10 | `equipment_not_connected` | 32-V-002 | equipment 32-V-002 has no process connections |  |
| warning | 11 | `component_not_connected` | 32-FV-024B | component 32-FV-024B is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | FV-024A | component FV-024A is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | HV-008 | component HV-008 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | TV-063 | component TV-063 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00901 | component VE-00901 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00902 | component VE-00902 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00903 | component VE-00903 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00905 | component VE-00905 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00906 | component VE-00906 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00907 | component VE-00907 is not on any line (add it to a line 'path') |  |
| warning | 11 | `component_not_connected` | VE-00909 | component VE-00909 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | FV-046 | component FV-046 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | FV-0524 | component FV-0524 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | MOV-006 | component MOV-006 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | MOV-008 | component MOV-008 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-01001 | component VE-01001 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-01004 | component VE-01004 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-01006 | component VE-01006 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-01007 | component VE-01007 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-01008 | component VE-01008 is not on any line (add it to a line 'path') |  |
| warning | 12 | `component_not_connected` | VE-1009 | component VE-1009 is not on any line (add it to a line 'path') |  |
| warning | 12 | `equipment_not_connected` | 32-K-001 | equipment 32-K-001 has no process connections |  |
| warning | 13 | `component_not_connected` | 32-FV-032A | component 32-FV-032A is not on any line (add it to a line 'path') |  |
| warning | 13 | `component_not_connected` | FV-032B | component FV-032B is not on any line (add it to a line 'path') |  |
| warning | 13 | `component_not_connected` | LV-020 | component LV-020 is not on any line (add it to a line 'path') |  |
| warning | 13 | `component_not_connected` | VE-01104 | component VE-01104 is not on any line (add it to a line 'path') |  |
| warning | 14 | `component_not_connected` | PV-403 | component PV-403 is not on any line (add it to a line 'path') |  |
| warning | 14 | `component_not_connected` | VE-01203 | component VE-01203 is not on any line (add it to a line 'path') |  |
| warning | 14 | `component_not_connected` | VE-0120E | component VE-0120E is not on any line (add it to a line 'path') |  |
| warning | 14 | `component_not_connected` | XV-012 | component XV-012 is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | 32-FV-054 | component 32-FV-054 is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | FV-044 | component FV-044 is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | FV-054 | component FV-054 is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | PV-047 | component PV-047 is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | PV-049A | component PV-049A is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | PV-344A | component PV-344A is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | XV-30E | component XV-30E is not on any line (add it to a line 'path') |  |
| warning | 18 | `component_not_connected` | XV-404 | component XV-404 is not on any line (add it to a line 'path') |  |
| warning | 23 | `equipment_not_connected` | 32-E-010 | equipment 32-E-010 has no process connections |  |
| warning | 26 | `equipment_not_connected` | 32-P-004A/B | equipment 32-P-004A/B has no process connections |  |
| warning | 26 | `equipment_not_connected` | 32-P-004B | equipment 32-P-004B has no process connections |  |
| warning | 27 | `equipment_not_connected` | 32-P-045B | equipment 32-P-045B has no process connections |  |
| warning | 28 | `equipment_not_connected` | 32-P-051B | equipment 32-P-051B has no process connections |  |
| warning | 29 | `equipment_not_connected` | 32-P-030A/B | equipment 32-P-030A/B has no process connections |  |
| warning | 30 | `component_not_connected` | 32-PSV-308A | component 32-PSV-308A is not on any line (add it to a line 'path') |  |
| warning | 30 | `component_not_connected` | PSV-308B | component PSV-308B is not on any line (add it to a line 'path') |  |
| warning | 30 | `component_not_connected` | TV-384 | component TV-384 is not on any line (add it to a line 'path') |  |
| warning | 30 | `equipment_not_connected` | 32-E-006A | equipment 32-E-006A has no process connections |  |
| warning | 30 | `equipment_not_connected` | 32-E-006C | equipment 32-E-006C has no process connections |  |
| warning | 30 | `equipment_not_connected` | 32-E-006E | equipment 32-E-006E has no process connections |  |
| warning | 30 | `equipment_not_connected` | 32-E-006F | equipment 32-E-006F has no process connections |  |
| warning | 30 | `equipment_not_connected` | 32-P-005A/B | equipment 32-P-005A/B has no process connections |  |
| warning | 30 | `equipment_not_connected` | 32-P-005B | equipment 32-P-005B has no process connections |  |
| warning | 30 | `instrument_not_located` | LT-310 | LT-310 (transmitter) senses the process but has no 'measures' location |  |
| warning | 30 | `instrument_not_located` | LT-341 | LT-341 (transmitter) senses the process but has no 'measures' location |  |
| warning | 30 | `instrument_not_located` | PT-005B | PT-005B (transmitter) senses the process but has no 'measures' location |  |
| warning | 31 | `equipment_not_connected` | 32-V-016 | equipment 32-V-016 has no process connections |  |
| warning | 32 | `component_not_connected` | PSV-311 | component PSV-311 is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | PSV-312 | component PSV-312 is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | PSV-313A | component PSV-313A is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | PSV-313B | component PSV-313B is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | PSV-350 | component PSV-350 is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | PSV-351 | component PSV-351 is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | SV-350 | component SV-350 is not on any line (add it to a line 'path') |  |
| warning | 32 | `component_not_connected` | VE-02601 | component VE-02601 is not on any line (add it to a line 'path') |  |
| warning | 32 | `equipment_not_connected` | 32-E-007A | equipment 32-E-007A has no process connections |  |
| warning | 32 | `equipment_not_connected` | 32-E-007A/B | equipment 32-E-007A/B has no process connections |  |
| warning | 32 | `equipment_not_connected` | 32-P-008A | equipment 32-P-008A has no process connections |  |
| warning | 32 | `equipment_not_connected` | 32-P-008A/B | equipment 32-P-008A/B has no process connections |  |
| warning | 32 | `equipment_not_connected` | 32-P-008B | equipment 32-P-008B has no process connections |  |
| warning | 33 | `component_not_connected` | 32-PSV-355 | component 32-PSV-355 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | PSV-319 | component PSV-319 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | PSV-355 | component PSV-355 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02702A | component VE-02702A is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02708 | component VE-02708 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02709 | component VE-02709 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02711 | component VE-02711 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02713 | component VE-02713 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-02714 | component VE-02714 is not on any line (add it to a line 'path') |  |
| warning | 33 | `component_not_connected` | VE-2704 | component VE-2704 is not on any line (add it to a line 'path') |  |
| warning | 33 | `equipment_not_connected` | 32-E-008A | equipment 32-E-008A has no process connections |  |
| warning | 33 | `equipment_not_connected` | 32-E-008B | equipment 32-E-008B has no process connections |  |
| warning | 33 | `instrument_not_located` | 32-PT-009B | 32-PT-009B (transmitter) senses the process but has no 'measures' location |  |
| warning | 33 | `instrument_not_located` | PS-320 | PS-320 (switch) senses the process but has no 'measures' location |  |
| warning | 34 | `component_not_connected` | VE-02801 | component VE-02801 is not on any line (add it to a line 'path') |  |
| warning | 34 | `component_not_connected` | VE-02803 | component VE-02803 is not on any line (add it to a line 'path') |  |
| warning | 35 | `component_not_connected` | PSV-401 | component PSV-401 is not on any line (add it to a line 'path') |  |
| warning | 35 | `component_not_connected` | PSV-403B | component PSV-403B is not on any line (add it to a line 'path') |  |
| warning | 35 | `component_not_connected` | SV-403C | component SV-403C is not on any line (add it to a line 'path') |  |
| warning | 35 | `equipment_not_connected` | 32-TK-001 | equipment 32-TK-001 has no process connections |  |
| warning | 36 | `component_not_connected` | VE-03001 | component VE-03001 is not on any line (add it to a line 'path') |  |
| warning | 36 | `component_not_connected` | VE-03006 | component VE-03006 is not on any line (add it to a line 'path') |  |
| warning | 36 | `instrument_not_located` | PS-009 | PS-009 (switch) senses the process but has no 'measures' location |  |
| warning | 36 | `instrument_not_located` | TT-104A | TT-104A (transmitter) senses the process but has no 'measures' location |  |
| warning | 37 | `equipment_not_connected` | 32-E-030 | equipment 32-E-030 has no process connections |  |
| warning | 37 | `equipment_not_connected` | 32-V-00 | equipment 32-V-00 has no process connections |  |
| warning | 37 | `equipment_not_connected` | 32-V-015 | equipment 32-V-015 has no process connections |  |
| warning | 37 | `instrument_not_located` | 32-ST-008 | 32-ST-008 (transmitter) senses the process but has no 'measures' location |  |
| warning | 37 | `near_duplicate_tags` | 32-V-00 | tags 32-V-00, 32-V-000 differ only in zero padding; probably one item drawn with inconsistent tags (check the sheets) |  |
| warning | 38 | `equipment_not_connected` | 32-F-002D | equipment 32-F-002D has no process connections |  |
| warning | 38 | `equipment_not_connected` | 32-VR-004B | equipment 32-VR-004B has no process connections |  |
| warning | 38 | `equipment_not_connected` | 32-VR-004D | equipment 32-VR-004D has no process connections |  |
| warning | 38 | `equipment_not_connected` | 32-VR-005 | equipment 32-VR-005 has no process connections |  |
| warning | 39 | `component_not_connected` | PSV-4118 | component PSV-4118 is not on any line (add it to a line 'path') |  |
| warning | 39 | `component_not_connected` | PSV-411B | component PSV-411B is not on any line (add it to a line 'path') |  |
| warning | 39 | `equipment_not_connected` | 32-F-002A | equipment 32-F-002A has no process connections |  |
| warning | 39 | `equipment_not_connected` | 32-F-002B | equipment 32-F-002B has no process connections |  |
| warning | 39 | `equipment_not_connected` | 32-K-003B | equipment 32-K-003B has no process connections |  |
| warning | 39 | `equipment_not_connected` | 32-P-012 | equipment 32-P-012 has no process connections |  |
| warning | 39 | `equipment_not_connected` | 32-P-012E | equipment 32-P-012E has no process connections |  |
| warning | 39 | `equipment_not_connected` | 32-V-007 | equipment 32-V-007 has no process connections |  |
| warning | 40 | `component_not_connected` | PSV-417 | component PSV-417 is not on any line (add it to a line 'path') |  |
| warning | 40 | `component_not_connected` | PSV-543 | component PSV-543 is not on any line (add it to a line 'path') |  |
| warning | 40 | `equipment_not_connected` | 32-F-009 | equipment 32-F-009 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-F-014 | equipment 32-F-014 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-K-005 | equipment 32-K-005 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-PK-007 | equipment 32-PK-007 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-V-039 | equipment 32-V-039 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-009 | equipment 32-VR-009 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-010 | equipment 32-VR-010 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-011 | equipment 32-VR-011 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-012 | equipment 32-VR-012 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-013 | equipment 32-VR-013 has no process connections |  |
| warning | 40 | `equipment_not_connected` | 32-VR-014 | equipment 32-VR-014 has no process connections |  |
| warning | 41 | `duplicate_tag` | 32-C-006#2 | tag '32-C-006' is used by more than one item on this sheet; the copy '32-C-006#2' was kept separate as '32-C-006#2' |  |
| warning | 41 | `duplicate_tag` | 32-P-014A/B#2 | tag '32-P-014A/B' is used by more than one item on this sheet; the copy '32-P-014A/B#2' was kept separate as '32-P-014A/B#2' |  |
| warning | 41 | `equipment_not_connected` | 03-A-54 | equipment 03-A-54 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-C-005 | equipment 32-C-005 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-C-006 | equipment 32-C-006 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-C-006#2 | equipment 32-C-006 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-C-007 | equipment 32-C-007 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-E-009 | equipment 32-E-009 has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-E-011A | equipment 32-E-011A has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-F-013A/B | equipment 32-F-013A/B has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-P-014A/B | equipment 32-P-014A/B has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-P-014A/B#2 | equipment 32-P-014A/B has no process connections |  |
| warning | 41 | `equipment_not_connected` | 32-P-016A/B | equipment 32-P-016A/B has no process connections |  |
| warning | 41 | `near_duplicate_tags` | 32-C-007 | tags 32-C-007, 32-C-07 differ only in zero padding; probably one item drawn with inconsistent tags (check the sheets) |  |
| warning | 42 | `equipment_not_connected` | 32-P-0132 | equipment 32-P-0132 has no process connections |  |
| warning | 42 | `equipment_not_connected` | 32-P-013A | equipment 32-P-013A has no process connections |  |
| warning | 42 | `equipment_not_connected` | 32-P-013C | equipment 32-P-013C has no process connections |  |
| warning | 42 | `instrument_not_located` | VT-03645 | VT-03645 (transmitter) senses the process but has no 'measures' location |  |
| warning | 43 | `equipment_not_connected` | 32-C-00Z | equipment 32-C-00Z has no process connections |  |
| warning | 43 | `equipment_not_connected` | 32-C-07 | equipment 32-C-07 has no process connections |  |
| warning | 43 | `equipment_not_connected` | 32-P-015A/B | equipment 32-P-015A/B has no process connections |  |
| warning | 43 | `equipment_not_connected` | 32-P-017A | equipment 32-P-017A has no process connections |  |
| warning | 43 | `equipment_not_connected` | 32-P-01Z | equipment 32-P-01Z has no process connections |  |
| warning | 44 | `duplicate_tag` | 32-V-004#2 | tag '32-V-004' is used by more than one item on this sheet; the copy '32-V-004#2' was kept separate as '32-V-004#2' |  |
| warning | 44 | `equipment_not_connected` | 32-E-012 | equipment 32-E-012 has no process connections |  |
| warning | 44 | `equipment_not_connected` | 32-E-013 | equipment 32-E-013 has no process connections |  |
| warning | 44 | `equipment_not_connected` | 32-P-015A | equipment 32-P-015A has no process connections |  |
| warning | 44 | `equipment_not_connected` | 32-P-015B | equipment 32-P-015B has no process connections |  |
| warning | 44 | `equipment_not_connected` | 32-V-004 | equipment 32-V-004 has no process connections |  |
| warning | 44 | `equipment_not_connected` | 32-V-004#2 | equipment 32-V-004 has no process connections |  |
| warning | 45 | `equipment_not_connected` | 32-E-03Z | equipment 32-E-03Z has no process connections |  |
| warning | 45 | `instrument_not_located` | ST-562 | ST-562 (transmitter) senses the process but has no 'measures' location |  |
| warning | 46 | `equipment_not_connected` | 32-E-018A/B | equipment 32-E-018A/B has no process connections |  |
| warning | 46 | `equipment_not_connected` | 32-E-04D | equipment 32-E-04D has no process connections |  |
| warning | 46 | `equipment_not_connected` | 32-EA-001 | equipment 32-EA-001 has no process connections |  |
| warning | 47 | `duplicate_tag` | 32-C-005#2 | tag '32-C-005' is used by more than one item on this sheet; the copy '32-C-005#2' was kept separate as '32-C-005#2' |  |
| warning | 47 | `duplicate_tag` | 32-C-00S#2 | tag '32-C-00S' is used by more than one item on this sheet; the copy '32-C-00S#2' was kept separate as '32-C-00S#2' |  |
| warning | 47 | `equipment_not_connected` | 32-C-005#2 | equipment 32-C-005 has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-C-00S | equipment 32-C-00S has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-C-00S#2 | equipment 32-C-00S has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-E-06L | equipment 32-E-06L has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-F-013B | equipment 32-F-013B has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-P-0146T | equipment 32-P-0146T has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-P-014B | equipment 32-P-014B has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-P-016A | equipment 32-P-016A has no process connections |  |
| warning | 47 | `equipment_not_connected` | 32-P-016B | equipment 32-P-016B has no process connections |  |
| warning | 48 | `duplicate_tag` | 32-V-008#2 | tag '32-V-008' is used by more than one item on this sheet; the copy '32-V-008#3' was kept separate as '32-V-008#2' |  |
| warning | 48 | `equipment_not_connected` | 32-E-011B | equipment 32-E-011B has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-E-011C | equipment 32-E-011C has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-E-011D | equipment 32-E-011D has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-P-018A/B | equipment 32-P-018A/B has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-P-019A/B | equipment 32-P-019A/B has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-V-008 | equipment 32-V-008 has no process connections |  |
| warning | 48 | `equipment_not_connected` | 32-V-008#2 | equipment 32-V-008 has no process connections |  |
| warning | 49 | `equipment_not_connected` | 32-P-018A | equipment 32-P-018A has no process connections |  |
| warning | 49 | `equipment_not_connected` | 32-P-018B | equipment 32-P-018B has no process connections |  |
| warning | 49 | `equipment_not_connected` | 32-P-019A | equipment 32-P-019A has no process connections |  |
| warning | 49 | `equipment_not_connected` | 32-P-019B | equipment 32-P-019B has no process connections |  |
| warning | 49 | `equipment_not_connected` | 32-V-000 | equipment 32-V-000 has no process connections |  |
| warning | 50 | `duplicate_tag` | 32-TK-011#2 | tag '32-TK-011' is used by more than one item on this sheet; the copy '32-TK-011#2' was kept separate as '32-TK-011#2' |  |
| warning | 50 | `equipment_not_connected` | 32-P-056 | equipment 32-P-056 has no process connections |  |
| warning | 50 | `equipment_not_connected` | 32-P-056A | equipment 32-P-056A has no process connections |  |
| warning | 50 | `equipment_not_connected` | 32-P-056B | equipment 32-P-056B has no process connections |  |
| warning | 50 | `equipment_not_connected` | 32-TK-011 | equipment 32-TK-011 has no process connections |  |
| warning | 50 | `equipment_not_connected` | 32-TK-011#2 | equipment 32-TK-011 has no process connections |  |
| warning | 51 | `equipment_not_connected` | 32-E-014A/B | equipment 32-E-014A/B has no process connections |  |
| warning | 51 | `equipment_not_connected` | 32-F-033 | equipment 32-F-033 has no process connections |  |
| warning | 51 | `equipment_not_connected` | 32-K-002 | equipment 32-K-002 has no process connections |  |
| warning | 51 | `equipment_not_connected` | 32-V-009 | equipment 32-V-009 has no process connections |  |
| warning | 52 | `duplicate_tag` | 32-V-009#2 | tag '32-V-009' is used by more than one item on this sheet; the copy '32-V-009#2' was kept separate as '32-V-009#2' |  |
| warning | 52 | `equipment_not_connected` | 32-C-008 | equipment 32-C-008 has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-E-015 | equipment 32-E-015 has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-02 | equipment 32-P-02 has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-020A | equipment 32-P-020A has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-020B | equipment 32-P-020B has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-020C | equipment 32-P-020C has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-021A | equipment 32-P-021A has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-P-021B | equipment 32-P-021B has no process connections |  |
| warning | 52 | `equipment_not_connected` | 32-V-009#2 | equipment 32-V-009 has no process connections |  |
| warning | 53 | `component_not_connected` | PSV-213 | component PSV-213 is not on any line (add it to a line 'path') |  |
| warning | 53 | `equipment_not_connected` | 32-E-014 | equipment 32-E-014 has no process connections |  |
| warning | 53 | `equipment_not_connected` | 32-E-015A/B | equipment 32-E-015A/B has no process connections |  |
| warning | 54 | `duplicate_tag` | 32-V-010#2 | tag '32-V-010' is used by more than one item on this sheet; the copy '32-V-010#3' was kept separate as '32-V-010#2' |  |
| warning | 54 | `equipment_not_connected` | 32-E-006 | equipment 32-E-006 has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-P-022A | equipment 32-P-022A has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-P-023B | equipment 32-P-023B has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-P-422A | equipment 32-P-422A has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-P-4234 | equipment 32-P-4234 has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-V-010 | equipment 32-V-010 has no process connections |  |
| warning | 54 | `equipment_not_connected` | 32-V-010#2 | equipment 32-V-010 has no process connections |  |
| warning | 55 | `equipment_not_connected` | 32-E-016 | equipment 32-E-016 has no process connections |  |
| warning | 55 | `equipment_not_connected` | 32-P-020A/B | equipment 32-P-020A/B has no process connections |  |
| warning | 56 | `equipment_not_connected` | 32-C-009 | equipment 32-C-009 has no process connections |  |
| warning | 56 | `equipment_not_connected` | 32-P-040A | equipment 32-P-040A has no process connections |  |
| warning | 56 | `equipment_not_connected` | 32-P-040B | equipment 32-P-040B has no process connections |  |
| warning | 56 | `equipment_not_connected` | 32-P-047 | equipment 32-P-047 has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-E-017A | equipment 32-E-017A has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-E-017B | equipment 32-E-017B has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-E-019A/B | equipment 32-E-019A/B has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-EA-0031F | equipment 32-EA-0031F has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-P-024A | equipment 32-P-024A has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-P-024B | equipment 32-P-024B has no process connections |  |
| warning | 57 | `equipment_not_connected` | 32-P-024C | equipment 32-P-024C has no process connections |  |
| warning | 58 | `component_not_connected` | PSV-222 | component PSV-222 is not on any line (add it to a line 'path') |  |
| warning | 58 | `equipment_not_connected` | 32-C-012 | equipment 32-C-012 has no process connections |  |
| warning | 58 | `equipment_not_connected` | 32-E-04Q | equipment 32-E-04Q has no process connections |  |
| warning | 58 | `equipment_not_connected` | 32-V-030 | equipment 32-V-030 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-C-000 | equipment 32-C-000 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-C-010 | equipment 32-C-010 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-E-039 | equipment 32-E-039 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-E-439 | equipment 32-E-439 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-EA-004 | equipment 32-EA-004 has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-P-046A | equipment 32-P-046A has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-P-046B | equipment 32-P-046B has no process connections |  |
| warning | 59 | `equipment_not_connected` | 32-V-439 | equipment 32-V-439 has no process connections |  |
| warning | 60 | `duplicate_tag` | 32-C-010#2 | tag '32-C-010' is used by more than one item on this sheet; the copy '32-C-010#2' was kept separate as '32-C-010#2' |  |
| warning | 60 | `equipment_not_connected` | 32-C-010#2 | equipment 32-C-010 has no process connections |  |
| warning | 60 | `equipment_not_connected` | 32-E-020A/B | equipment 32-E-020A/B has no process connections |  |
| warning | 60 | `equipment_not_connected` | 32-P-025A | equipment 32-P-025A has no process connections |  |
| warning | 60 | `equipment_not_connected` | 32-P-025B | equipment 32-P-025B has no process connections |  |
| warning | 60 | `equipment_not_connected` | 32-V-023 | equipment 32-V-023 has no process connections |  |
| warning | 60 | `instrument_not_located` | LT-240 | LT-240 (transmitter) senses the process but has no 'measures' location |  |
| warning | 61 | `component_not_connected` | FV-276 | component FV-276 is not on any line (add it to a line 'path') |  |
| warning | 61 | `equipment_not_connected` | 32-B-451 | equipment 32-B-451 has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-E-019 | equipment 32-E-019 has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-E-020 | equipment 32-E-020 has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-E-021 | equipment 32-E-021 has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-E-022A/B | equipment 32-E-022A/B has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-E-023 | equipment 32-E-023 has no process connections |  |
| warning | 61 | `equipment_not_connected` | 32-P-025A/B | equipment 32-P-025A/B has no process connections |  |
| warning | 62 | `component_not_connected` | LV-245 | component LV-245 is not on any line (add it to a line 'path') |  |
| warning | 62 | `component_not_connected` | PSV-2290 | component PSV-2290 is not on any line (add it to a line 'path') |  |
| warning | 62 | `equipment_not_connected` | 32-C-011 | equipment 32-C-011 has no process connections |  |
| warning | 62 | `equipment_not_connected` | 32-E-025A | equipment 32-E-025A has no process connections |  |
| warning | 62 | `equipment_not_connected` | 32-P-028A | equipment 32-P-028A has no process connections |  |
| warning | 62 | `equipment_not_connected` | 32-P-028B | equipment 32-P-028B has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-E-024A/B | equipment 32-E-024A/B has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-P-026A | equipment 32-P-026A has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-P-026B | equipment 32-P-026B has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-P-027A | equipment 32-P-027A has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-P-027R | equipment 32-P-027R has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-P-426A/E | equipment 32-P-426A/E has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-PK-012 | equipment 32-PK-012 has no process connections |  |
| warning | 63 | `equipment_not_connected` | 32-V-013 | equipment 32-V-013 has no process connections |  |
| warning | 65 | `component_not_connected` | PSV-1715 | component PSV-1715 is not on any line (add it to a line 'path') |  |
| warning | 65 | `component_not_connected` | PSV-1749 | component PSV-1749 is not on any line (add it to a line 'path') |  |
| warning | 65 | `component_not_connected` | PSV-1761 | component PSV-1761 is not on any line (add it to a line 'path') |  |
| warning | 65 | `component_not_connected` | PSV-1780 | component PSV-1780 is not on any line (add it to a line 'path') |  |
| warning | 65 | `component_not_connected` | PSV-1784 | component PSV-1784 is not on any line (add it to a line 'path') |  |
| warning | 65 | `component_not_connected` | PSV-1784#2 | component PSV-1784 is not on any line (add it to a line 'path') |  |
| warning | 65 | `duplicate_tag` | 32-V-508#2 | tag '32-V-508' is used by more than one item on this sheet; the copy '32-V-508#2' was kept separate as '32-V-508#2' |  |
| warning | 65 | `duplicate_tag` | PSV-1784#2 | tag 'PSV-1784' is used by more than one item on this sheet; the copy 'PSV-1784#2' was kept separate as 'PSV-1784#2' |  |
| warning | 65 | `equipment_not_connected` | 32-V-508 | equipment 32-V-508 has no process connections |  |
| warning | 65 | `equipment_not_connected` | 32-V-508#2 | equipment 32-V-508 has no process connections |  |
| warning | 66 | `equipment_not_connected` | 32-P-010A | equipment 32-P-010A has no process connections |  |
| warning | 66 | `equipment_not_connected` | 32-P-010B | equipment 32-P-010B has no process connections |  |
| warning | 66 | `equipment_not_connected` | 32-TK-002 | equipment 32-TK-002 has no process connections |  |
| warning | 66 | `equipment_not_connected` | 32-TK-003 | equipment 32-TK-003 has no process connections |  |
| warning | 67 | `equipment_not_connected` | 32-P-011A | equipment 32-P-011A has no process connections |  |
| warning | 67 | `equipment_not_connected` | 32-P-011B | equipment 32-P-011B has no process connections |  |
| warning | 67 | `equipment_not_connected` | 32-TK-004 | equipment 32-TK-004 has no process connections |  |
| warning | 68 | `duplicate_tag` | 32-TK-005#2 | tag '32-TK-005' is used by more than one item on this sheet; the copy '32-TK-005#2' was kept separate as '32-TK-005#2' |  |
| warning | 68 | `equipment_not_connected` | 32-P-012A | equipment 32-P-012A has no process connections |  |
| warning | 68 | `equipment_not_connected` | 32-P-012A/B | equipment 32-P-012A/B has no process connections |  |
| warning | 68 | `equipment_not_connected` | 32-P-012B | equipment 32-P-012B has no process connections |  |
| warning | 68 | `equipment_not_connected` | 32-TK-005 | equipment 32-TK-005 has no process connections |  |
| warning | 68 | `equipment_not_connected` | 32-TK-005#2 | equipment 32-TK-005 has no process connections |  |
| warning | 69 | `duplicate_tag` | 32-P-044A/B#2 | tag '32-P-044A/B' is used by more than one item on this sheet; the copy '32-P-044A/B#3' was kept separate as '32-P-044A/B#2' |  |
| warning | 69 | `equipment_not_connected` | 32-F-001 | equipment 32-F-001 has no process connections |  |
| warning | 69 | `equipment_not_connected` | 32-F-01Z | equipment 32-F-01Z has no process connections |  |
| warning | 69 | `equipment_not_connected` | 32-K-004 | equipment 32-K-004 has no process connections |  |
| warning | 69 | `equipment_not_connected` | 32-P-044A/B | equipment 32-P-044A/B has no process connections |  |
| warning | 69 | `equipment_not_connected` | 32-P-044A/B#2 | equipment 32-P-044A/B has no process connections |  |
| warning | 69 | `equipment_not_connected` | 32-UT-002 | equipment 32-UT-002 has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-V-037 | equipment 32-V-037 has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-J-006 | equipment 32-J-006 has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-ST-001 | equipment 32-ST-001 has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-P-038A | equipment 32-P-038A has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-P-038B | equipment 32-P-038B has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-F-032A/B | equipment 32-F-032A/B has no process connections |  |
| warning | 70 | `equipment_not_connected` | 32-UT-004 | equipment 32-UT-004 has no process connections |  |
| warning | 71 | `equipment_not_connected` | 32-E-026A/B | equipment 32-E-026A/B has no process connections |  |
| warning | 71 | `equipment_not_connected` | 32-EA-006 | equipment 32-EA-006 has no process connections |  |
| warning | 71 | `equipment_not_connected` | 32-P-042A | equipment 32-P-042A has no process connections |  |
| warning | 71 | `equipment_not_connected` | 32-P-042B | equipment 32-P-042B has no process connections |  |
| warning | 71 | `equipment_not_connected` | 32-TK-008 | equipment 32-TK-008 has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-C-013 | equipment 32-C-013 has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-E-029 | equipment 32-E-029 has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-E-038 | equipment 32-E-038 has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-P-031A | equipment 32-P-031A has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-P-031B | equipment 32-P-031B has no process connections |  |
| warning | 72 | `equipment_not_connected` | 32-V-018 | equipment 32-V-018 has no process connections |  |
| warning | 73 | `equipment_not_connected` | 32-C-014 | equipment 32-C-014 has no process connections |  |
| warning | 73 | `equipment_not_connected` | 32-EA-005 | equipment 32-EA-005 has no process connections |  |
| warning | 73 | `equipment_not_connected` | 32-P-032A | equipment 32-P-032A has no process connections |  |
| warning | 73 | `equipment_not_connected` | 32-P-032B | equipment 32-P-032B has no process connections |  |
| warning | 73 | `equipment_not_connected` | 32-P-033 | equipment 32-P-033 has no process connections |  |
| warning | 74 | `equipment_not_connected` | 32-V-033 | equipment 32-V-033 has no process connections |  |
| warning | 74 | `equipment_not_connected` | 32-E-028 | equipment 32-E-028 has no process connections |  |
| warning | 74 | `equipment_not_connected` | 32-DS-001 | equipment 32-DS-001 has no process connections |  |
| warning | 77 | `equipment_not_connected` | 32-V-003 | equipment 32-V-003 has no process connections |  |
| warning | 77 | `equipment_not_connected` | 32-P-043A | equipment 32-P-043A has no process connections |  |
| warning | 77 | `equipment_not_connected` | 32-P-043B | equipment 32-P-043B has no process connections |  |
| warning | 77 | `equipment_not_connected` | 32-DS-005 | equipment 32-DS-005 has no process connections |  |
| warning | 83 | `equipment_not_connected` | 32-V-036 | equipment 32-V-036 has no process connections |  |
| warning | 83 | `equipment_not_connected` | 32-E-068 | equipment 32-E-068 has no process connections |  |
| warning | 83 | `equipment_not_connected` | 32-P-053A | equipment 32-P-053A has no process connections |  |
| warning | 83 | `equipment_not_connected` | 32-J-007 | equipment 32-J-007 has no process connections |  |
| warning | 85 | `equipment_not_connected` | 32-V-038 | equipment 32-V-038 has no process connections |  |
| warning | 88 | `equipment_not_connected` | 32-ST-101 | equipment 32-ST-101 has no process connections |  |
| warning | 88 | `equipment_not_connected` | 32-V-504 | equipment 32-V-504 has no process connections |  |
| warning | 88 | `equipment_not_connected` | 32-V-509 | equipment 32-V-509 has no process connections |  |
| warning | 88 | `equipment_not_connected` | 32-VR-501 | equipment 32-VR-501 has no process connections |  |
| warning | 90 | `equipment_not_connected` | 32-F-503A | equipment 32-F-503A has no process connections |  |
| warning | 90 | `equipment_not_connected` | 32-F-503B | equipment 32-F-503B has no process connections |  |
| warning | 90 | `equipment_not_connected` | 32-V-505 | equipment 32-V-505 has no process connections |  |
| warning | 93 | `equipment_not_connected` | 32-E-006A/F | equipment 32-E-006A/F has no process connections |  |
| warning | 93 | `equipment_not_connected` | 32-EA-007A | equipment 32-EA-007A has no process connections |  |
| warning | 93 | `equipment_not_connected` | 32-EA-007B | equipment 32-EA-007B has no process connections |  |
| warning | 93 | `equipment_not_connected` | 32-P-005A | equipment 32-P-005A has no process connections |  |
| warning | 94 | `equipment_not_connected` | 32-MEA-006 | equipment 32-MEA-006 has no process connections |  |
| warning | 94 | `equipment_not_connected` | 32-TK-006 | equipment 32-TK-006 has no process connections |  |
| warning | 97 | `equipment_not_connected` | 32-V-014 | equipment 32-V-014 has no process connections |  |
| warning | 97 | `equipment_not_connected` | 32-FA-005 | equipment 32-FA-005 has no process connections |  |
| warning | 97 | `equipment_not_connected` | 32-MEA-005 | equipment 32-MEA-005 has no process connections |  |
| warning | 111 | `component_not_connected` | MV-2 | component MV-2 is not on any line (add it to a line 'path') |  |
| warning | 111 | `component_not_connected` | CV-2 | component CV-2 is not on any line (add it to a line 'path') |  |
| warning | 115 | `equipment_not_connected` | 32-V-017 | equipment 32-V-017 has no process connections |  |
| warning | 134 | `equipment_not_connected` | 32-ST-004 | equipment 32-ST-004 has no process connections |  |
| warning | 135 | `equipment_not_connected` | 32-R-003 | equipment 32-R-003 has no process connections |  |
| info |  | `loop_no_sensor` | LOOP:F-213 | control loop F-213 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:F-235 | control loop F-235 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:F-251 | control loop F-251 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:F-272 | control loop F-272 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:F-31 | control loop F-31 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:P-270 | control loop P-270 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:P-32 | control loop P-32 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:T-013 | control loop T-013 has a controller but no sensor |  |
| info |  | `loop_no_sensor` | LOOP:T-020 | control loop T-020 has a controller but no sensor |  |
| info | 4 | `loop_no_signals` | TC-013 | controller TC-013 has no signal lines; loop T-013 built from tag numbers only |  |
| info | 4 | `loop_no_signals` | TC-020 | controller TC-020 has no signal lines; loop T-020 built from tag numbers only |  |
| info | 23 | `isolated_instrument` | HS-32015 | HS-32015 has no connections at all |  |
| info | 23 | `isolated_instrument` | TI-10 | TI-10 has no connections at all |  |
| info | 30 | `isolated_instrument` | LT-310 | LT-310 has no connections at all |  |
| info | 30 | `isolated_instrument` | LT-341 | LT-341 has no connections at all |  |
| info | 33 | `isolated_instrument` | 32-PT-009B | 32-PT-009B has no connections at all |  |
| info | 33 | `isolated_instrument` | LALL-342 | LALL-342 has no connections at all |  |
| info | 33 | `isolated_instrument` | PS-320 | PS-320 has no connections at all |  |
| info | 33 | `loop_no_signals` | FC-31 | controller FC-31 has no signal lines; loop F-31 built from tag numbers only |  |
| info | 35 | `loop_no_signals` | PC-32 | controller PC-32 has no signal lines; loop P-32 built from tag numbers only |  |
| info | 36 | `isolated_instrument` | PC-320306 | PC-320306 has no connections at all |  |
| info | 36 | `isolated_instrument` | PS-009 | PS-009 has no connections at all |  |
| info | 36 | `isolated_instrument` | TT-104A | TT-104A has no connections at all |  |
| info | 36 | `non_isa_tag` | PC-320306 | instrument tag 'PC-320306' does not parse as ISA-5.1 |  |
| info | 37 | `isolated_instrument` | 32-ST-008 | 32-ST-008 has no connections at all |  |
| info | 42 | `isolated_instrument` | VT-03645 | VT-03645 has no connections at all |  |
| info | 43 | `isolated_instrument` | PY-215 | PY-215 has no connections at all |  |
| info | 43 | `loop_no_signals` | FC-213 | controller FC-213 has no signal lines; loop F-213 built from tag numbers only |  |
| info | 45 | `isolated_instrument` | ST-562 | ST-562 has no connections at all |  |
| info | 48 | `loop_no_signals` | FC-235 | controller FC-235 has no signal lines; loop F-235 built from tag numbers only |  |
| info | 54 | `loop_no_signals` | FC-238 | controller FC-238 has no signal lines; loop F-238 built from tag numbers only |  |
| info | 54 | `loop_no_signals` | FC-251 | controller FC-251 has no signal lines; loop F-251 built from tag numbers only |  |
| info | 59 | `loop_no_signals` | FC-272 | controller FC-272 has no signal lines; loop F-272 built from tag numbers only |  |
| info | 60 | `isolated_instrument` | LT-240 | LT-240 has no connections at all |  |
| info | 62 | `loop_no_signals` | PC-270 | controller PC-270 has no signal lines; loop P-270 built from tag numbers only |  |
| info | 63 | `isolated_instrument` | PDI-266 | PDI-266 has no connections at all |  |
| info | 70 | `unknown_kind` | 32-J-006 | equipment kind 'ejector' not in vocabulary |  |
| info | 70 | `unknown_kind` | 32-ST-001 | equipment kind 'steam_trap_station' not in vocabulary |  |
| info | 70 | `unknown_kind` | 32-UT-004 | equipment kind 'utility_package' not in vocabulary |  |
| info | 71 | `unknown_kind` | 32-E-026A/B | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 71 | `unknown_kind` | 32-EA-006 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 72 | `unknown_kind` | 32-E-029 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 72 | `unknown_kind` | 32-E-038 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 73 | `unknown_kind` | 32-EA-005 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 74 | `unknown_kind` | 32-E-028 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 74 | `unknown_kind` | 32-DS-001 | equipment kind 'desuperheater_or_system' not in vocabulary |  |
| info | 77 | `unknown_kind` | 32-DS-005 | equipment kind 'desuperheater_or_system' not in vocabulary |  |
| info | 83 | `unknown_kind` | 32-E-068 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 83 | `unknown_kind` | 32-J-007 | equipment kind 'ejector' not in vocabulary |  |
| info | 84 | `unknown_kind` | 32-UT-002 | equipment kind 'utility_package' not in vocabulary |  |
| info | 85 | `unknown_kind` | 32-E-012 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 88 | `unknown_kind` | 32-ST-101 | equipment kind 'steam_trap_station' not in vocabulary |  |
| info | 88 | `unknown_kind` | 32-VR-501 | equipment kind 'valve_rack' not in vocabulary |  |
| info | 93 | `unknown_kind` | 32-E-006A/F | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 93 | `unknown_kind` | 32-EA-007A | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 93 | `unknown_kind` | 32-EA-007B | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 94 | `unknown_kind` | 32-E-026A/B | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 94 | `unknown_kind` | 32-EA-006 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 94 | `unknown_kind` | 32-MEA-006 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 97 | `unknown_kind` | 32-MEA-005 | equipment kind 'heat_exchanger_or_air_cooler' not in vocabulary |  |
| info | 134 | `unknown_kind` | 32-V-034 | equipment kind 'vertical_vessel' not in vocabulary |  |
| info | 134 | `unknown_kind` | 32-ST-004 | equipment kind 'storage_tank' not in vocabulary |  |
