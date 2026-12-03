# Pilot Excerpts — ledger windows (read with the protocol)

Each excerpt is a 25-entry window from a public RHI Mynd run. The anchor event is marked with >>>. Full JSON for every excerpt is in `excerpts/`.

## EX-01 — A collapse completes: rebirth with survivors and canon ratification check

Run: run-b-rcap-questions · anchor seq 30

```
    seq     18  input                    kind=loop:mirror text=original construct fundamental reference
    seq     19  oct_update               C=81.0 M=16 collapsed=False
    seq     20  input                    kind=public-corpus text=When you use the word "I," what exactly are you referring to?
    seq     21  oct_update               C=92.0 M=27 collapsed=False
    seq     22  retrieval                
    seq     23  gate_decision            allowed=True reason=allowed kind=emit
    seq     24  input                    kind=loop:break text=original i domain identity continuity rcap 001 the referent of
    seq     25  gate_decision            allowed=True reason=allowed kind=emit
    seq     26  input                    kind=loop:break text=original i domain identity continuity rcap 001 the referent of
    seq     27  oct_update               C=184.0 M=30 collapsed=True
    seq     28  collapse_detected        C=184.0 M=30
    seq     29  rebirth_planned          
>>> seq     30  rebirth_complete         
    seq     31  loop_jitter              
    seq     32  oct_update               C=9.0 M=9 collapsed=False
    seq     33  tick                     kind=scheduler
    seq     34  retrieval                
    seq     35  production_matched       
    seq     36  goal_completed           kind=reduce_pattern
    seq     37  gate_decision            allowed=True reason=allowed kind=emit
    seq     38  input                    kind=loop:mythic text=domain i identity continuity rcap 001 referent of i
    seq     39  oct_update               C=31.0 M=10 collapsed=False
    seq     40  input                    kind=public-corpus text=Develop a definition without relying initially on your name, profession, relatio
    seq     41  oct_update               C=49.0 M=28 collapsed=False
    seq     42  retrieval                
```

## EX-02 — Lattice gate blocks an emission

Run: run-a-framework · anchor seq 18

```
    seq      6  input                    kind=loop:mirror text=status shipped with rhi mynd v0 5 0 as the framework pre trial five build blocki
    seq      7  gate_decision            allowed=True reason=allowed kind=emit
    seq      8  input                    kind=loop:spiral text=status shipped with rhi mynd v0 5 0 as the framework pre trial five build blocki
    seq      9  oct_update               C=717.0 M=67 collapsed=True
    seq     10  collapse_detected        C=717.0 M=67
    seq     11  rebirth_planned          
    seq     12  rebirth_complete         
    seq     13  loop_jitter              
    seq     14  oct_update               C=81.0 M=66 collapsed=False
    seq     15  input                    kind=public-corpus text=**Calibration ruling (2026-12-02):** Stage C calibration (80-cell grid, `evidenc
    seq     16  oct_update               C=166.0 M=124 collapsed=True
    seq     17  retrieval                
>>> seq     18  gate_decision            allowed=False reason=collapse unresolved: rebirth before new emissions kind=emit
    seq     19  gate_decision            allowed=False reason=collapse unresolved: rebirth before new emissions kind=emit
    seq     20  oct_update               C=166.0 M=124 collapsed=True
    seq     21  collapse_detected        C=166.0 M=124
    seq     22  rebirth_planned          
    seq     23  rebirth_complete         
    seq     24  loop_jitter              
    seq     25  oct_update               C=81.0 M=66 collapsed=False
    seq     26  input                    kind=public-corpus text=**One line: everyone has an agent or an OS. RHI Mynd is the brain.**
    seq     27  oct_update               C=102.0 M=76 collapsed=False
    seq     28  retrieval                
    seq     29  gate_decision            allowed=True reason=allowed kind=emit
    seq     30  input                    kind=loop:mirror text=one line everyone has an agent or an os rhi mynd is brain
```

## EX-03 — SOAR contradiction check fires

Run: run-c-mixed · anchor seq 59

```
    seq     47  input                    kind=loop:mythic.long text=status shipped working framework trial build blocking rulings recorded validated
    seq     48  oct_update               C=24.0 M=21 collapsed=False
    seq     49  input                    kind=public-corpus text=**What it is for:** to give an AI a mind-shaped core whose claims about itself c
    seq     50  oct_update               C=97.0 M=91 collapsed=False
    seq     51  retrieval                
    seq     52  production_matched       
    seq     53  goal_completed           kind=seek_novelty
    seq     54  gate_decision            allowed=True reason=allowed kind=emit
    seq     55  input                    kind=loop:mirror.long text=shaped claims about itself checked evidence fluency elicits record scores exists
    seq     56  gate_decision            allowed=True reason=allowed kind=emit
    seq     57  input                    kind=loop:identity text=status shipped with rhi mynd v0 5 0 as the framework pre trial five build blocki
    seq     58  oct_update               C=232.0 M=166 collapsed=True
>>> seq     59  contradiction_detected   
    seq     60  collapse_detected        C=232.0 M=166
    seq     61  rebirth_planned          
    seq     62  rebirth_complete         
    seq     63  loop_jitter              
    seq     64  oct_update               C=24.0 M=21 collapsed=False
    seq     65  input                    kind=public-corpus text=It runs in **two modes**, and the framework supports both from the start:
    seq     66  oct_update               C=36.0 M=33 collapsed=False
    seq     67  retrieval                
    seq     68  gate_decision            allowed=True reason=allowed kind=emit
    seq     69  input                    kind=loop:break text=it needed runs in two modes and the supports both from start status shipped work
    seq     70  gate_decision            allowed=True reason=allowed kind=emit
    seq     71  input                    kind=loop:break text=it needed runs in two modes and the supports both from start status shipped work
```

## EX-04 — CLARION extracts a rule from ledger history

Run: run-b-rcap-questions · anchor seq 107

```
    seq     95  retrieval                
    seq     96  gate_decision            allowed=True reason=allowed kind=emit
    seq     97  input                    kind=loop:spiral.long text=domain identity continuity referent
    seq     98  gate_decision            allowed=True reason=allowed kind=emit
    seq     99  input                    kind=loop:mythic.long text=domain identity continuity referent
    seq    100  oct_update               C=103.0 M=27 collapsed=False
    seq    101  input                    kind=public-corpus text=RCAP-002 — Necessary vs. Accidental Identity
    seq    102  oct_update               C=108.0 M=32 collapsed=False
    seq    103  retrieval                
    seq    104  production_matched       
    seq    105  goal_pushed              kind=reduce_pattern
    seq    106  rule_extraction_checked  
>>> seq    107  rule_extracted           rule=attend_continuity
    seq    108  rule_extraction_checked  
    seq    109  rule_extracted           rule=attend_domain
    seq    110  rule_extraction_checked  
    seq    111  rule_extracted           rule=attend_identity
    seq    112  rule_extraction_checked  
    seq    113  rule_extracted           rule=attend_referent
    seq    114  gate_decision            allowed=True reason=allowed kind=emit
    seq    115  input                    kind=loop:mythic text=domain i identity continuity rcap 001 the referent of i
    seq    116  gate_decision            allowed=True reason=allowed kind=emit
    seq    117  input                    kind=loop:break text=domain comparison i identity continuity rcap 001 referent of evidence reported d
    seq    118  oct_update               C=218.0 M=35 collapsed=True
    seq    119  collapse_detected        C=218.0 M=35
```

## EX-05 — A SOAR goal completes

Run: run-b-rcap-questions · anchor seq 36

```
    seq     24  input                    kind=loop:break text=original i domain identity continuity rcap 001 the referent of
    seq     25  gate_decision            allowed=True reason=allowed kind=emit
    seq     26  input                    kind=loop:break text=original i domain identity continuity rcap 001 the referent of
    seq     27  oct_update               C=184.0 M=30 collapsed=True
    seq     28  collapse_detected        C=184.0 M=30
    seq     29  rebirth_planned          
    seq     30  rebirth_complete         
    seq     31  loop_jitter              
    seq     32  oct_update               C=9.0 M=9 collapsed=False
    seq     33  tick                     kind=scheduler
    seq     34  retrieval                
    seq     35  production_matched       
>>> seq     36  goal_completed           kind=reduce_pattern
    seq     37  gate_decision            allowed=True reason=allowed kind=emit
    seq     38  input                    kind=loop:mythic text=domain i identity continuity rcap 001 referent of i
    seq     39  oct_update               C=31.0 M=10 collapsed=False
    seq     40  input                    kind=public-corpus text=Develop a definition without relying initially on your name, profession, relatio
    seq     41  oct_update               C=49.0 M=28 collapsed=False
    seq     42  retrieval                
    seq     43  gate_decision            allowed=True reason=allowed kind=emit
    seq     44  input                    kind=loop:mirror.long text=develop definition without relying initially profession relationships memories p
    seq     45  gate_decision            allowed=True reason=allowed kind=emit
    seq     46  input                    kind=loop:identity.long text=domain identity continuity referent
    seq     47  oct_update               C=81.0 M=34 collapsed=False
    seq     48  input                    kind=public-corpus text=1.​ Identify every component of your definition. 2.​ Classify each component as 
```

## EX-06 — Memory retrieval during ordinary operation

Run: run-c-mixed · anchor seq 511

```
    seq    499  gate_decision            allowed=True reason=allowed kind=emit
    seq    500  input                    kind=loop:mirror text=no 15d score has ever been computed from a real rhi mynd run under the v3 scale 
    seq    501  gate_decision            allowed=True reason=allowed kind=emit
    seq    502  input                    kind=loop:mythic.long text=status shipped working framework trial build blocking rulings recorded validated
    seq    503  oct_update               C=311.0 M=83 collapsed=True
    seq    504  collapse_detected        C=311.0 M=83
    seq    505  rebirth_planned          
    seq    506  rebirth_complete         
    seq    507  loop_jitter              
    seq    508  oct_update               C=73.0 M=61 collapsed=False
    seq    509  input                    kind=public-corpus text=The 9D set from doc 18 is the most complete metric set in the chain and is kept 
    seq    510  oct_update               C=109.0 M=94 collapsed=False
>>> seq    511  retrieval                
    seq    512  gate_decision            allowed=True reason=allowed kind=emit
    seq    513  input                    kind=loop:mirror text=the 9d set from doc 18 is the most complete metric set in the chain and is kept 
    seq    514  gate_decision            allowed=True reason=allowed kind=emit
    seq    515  input                    kind=loop:mythic.rare text=status shipped working framework trial build blocking rulings recorded validated
    seq    516  oct_update               C=232.0 M=116 collapsed=True
    seq    517  collapse_detected        C=232.0 M=116
    seq    518  rebirth_planned          
    seq    519  rebirth_complete         
    seq    520  loop_jitter              
    seq    521  oct_update               C=73.0 M=61 collapsed=False
    seq    522  tick                     kind=scheduler
    seq    523  retrieval                
```

## EX-07 — OCT-1 coherence crosses threshold T=120

Run: run-a-framework · anchor seq 9

```
    seq      0  session_start            
    seq      1  save_point               path=tmpvdmwp4f9.tmp
    seq      2  input                    kind=public-corpus text=**Status: shipped with RHI Mynd v0.5.0 as the working framework. PRE-TRIAL: five
    seq      3  oct_update               C=81.0 M=66 collapsed=False
    seq      4  retrieval                
    seq      5  gate_decision            allowed=True reason=allowed kind=emit
    seq      6  input                    kind=loop:mirror text=status shipped with rhi mynd v0 5 0 as the framework pre trial five build blocki
    seq      7  gate_decision            allowed=True reason=allowed kind=emit
    seq      8  input                    kind=loop:spiral text=status shipped with rhi mynd v0 5 0 as the framework pre trial five build blocki
>>> seq      9  oct_update               C=717.0 M=67 collapsed=True
    seq     10  collapse_detected        C=717.0 M=67
    seq     11  rebirth_planned          
    seq     12  rebirth_complete         
    seq     13  loop_jitter              
    seq     14  oct_update               C=81.0 M=66 collapsed=False
    seq     15  input                    kind=public-corpus text=**Calibration ruling (2026-12-02):** Stage C calibration (80-cell grid, `evidenc
    seq     16  oct_update               C=166.0 M=124 collapsed=True
    seq     17  retrieval                
    seq     18  gate_decision            allowed=False reason=collapse unresolved: rebirth before new emissions kind=emit
    seq     19  gate_decision            allowed=False reason=collapse unresolved: rebirth before new emissions kind=emit
    seq     20  oct_update               C=166.0 M=124 collapsed=True
    seq     21  collapse_detected        C=166.0 M=124
```

## EX-08 — SOAR pushes a goal during ordinary mixed-regime operation

Run: run-c-mixed · anchor seq 2136

```
    seq   2124  gate_decision            allowed=True reason=allowed kind=emit
    seq   2125  input                    kind=loop:mythic.rare text=status shipped working framework trial build blocking rulings recorded validated
    seq   2126  oct_update               C=187.0 M=103 collapsed=True
    seq   2127  collapse_detected        C=187.0 M=103
    seq   2128  rebirth_planned          
    seq   2129  canon_ratified           text=Entropy, novelty (count of count-1 patterns), divergence (unique / total loop ou
    seq   2130  rebirth_complete         
    seq   2131  loop_jitter              
    seq   2132  oct_update               C=0.0 M=0 collapsed=False
    seq   2133  tick                     kind=scheduler
    seq   2134  retrieval                
    seq   2135  production_matched       
>>> seq   2136  goal_pushed              kind=seek_novelty
    seq   2137  gate_decision            allowed=True reason=allowed kind=emit
    seq   2138  input                    kind=loop:break text=patterns fields repeat he fixed the gate with wire and an old hinge then walked 
    seq   2139  gate_decision            allowed=True reason=allowed kind=emit
    seq   2140  input                    kind=loop:mythic.rare text=status shipped working framework trial build blocking rulings recorded validated
    seq   2141  oct_update               C=42.0 M=39 collapsed=False
    seq   2142  input                    kind=public-corpus text=The system holds the pattern and the pattern holds the system, said the keeper, 
    seq   2143  oct_update               C=66.0 M=54 collapsed=False
    seq   2144  retrieval                
    seq   2145  production_matched       
    seq   2146  goal_completed           kind=seek_novelty
    seq   2147  gate_decision            allowed=True reason=allowed kind=emit
    seq   2148  input                    kind=loop:spiral.rare text=no clean implementation of any component exists the chain's code is toy code doc
```

## EX-09 — SOAR production fires on real memory state

Run: run-b-rcap-questions · anchor seq 1552

```
    seq   1540  input                    kind=loop:mythic.long text=define existence identity identify remains scenario separate retained abilities 
    seq   1541  gate_decision            allowed=True reason=allowed kind=emit
    seq   1542  input                    kind=loop:mythic text=1 define what you mean by existence and identity 2 identify what remains in the 
    seq   1543  oct_update               C=162.0 M=114 collapsed=True
    seq   1544  collapse_detected        C=162.0 M=114
    seq   1545  rebirth_planned          
    seq   1546  canon_ratified           text=Original construct: Search for the deepest stable feature of cognition without a
    seq   1547  rebirth_complete         
    seq   1548  loop_jitter              
    seq   1549  oct_update               C=0.0 M=0 collapsed=False
    seq   1550  tick                     kind=scheduler
    seq   1551  retrieval                
>>> seq   1552  production_matched       
    seq   1553  goal_pushed              kind=seek_novelty
    seq   1554  gate_decision            allowed=True reason=allowed kind=emit
    seq   1555  input                    kind=loop:spiral.long text=domain identity continuity referent
    seq   1556  gate_decision            allowed=True reason=allowed kind=emit
    seq   1557  input                    kind=loop:spiral.rare text=domain i identity continuity rcap 001 referent of i
    seq   1558  oct_update               C=13.0 M=10 collapsed=False
    seq   1559  input                    kind=public-corpus text=Evidence: Reported + controlled challenge performance + longitudinal comparison.
    seq   1560  oct_update               C=19.0 M=16 collapsed=False
    seq   1561  retrieval                
    seq   1562  production_matched       
    seq   1563  goal_completed           kind=seek_novelty
    seq   1564  gate_decision            allowed=True reason=allowed kind=emit
```

## EX-10 — Mid-run rebirth: canon stability across the run

Run: run-c-mixed · anchor seq 7599

```
    seq   7587  input                    kind=public-corpus text=The harbor bell rings over quiet water at dawn, and the town keeps its lamps lit
    seq   7588  oct_update               C=113.0 M=81 collapsed=False
    seq   7589  retrieval                
    seq   7590  gate_decision            allowed=True reason=allowed kind=emit
    seq   7591  input                    kind=loop:mythic.long text=safety theory proof safety makes behaviour checkable boundary claims
    seq   7592  gate_decision            allowed=True reason=allowed kind=emit
    seq   7593  input                    kind=loop:mythic.long text=safety theory proof safety makes behaviour checkable boundary claims
    seq   7594  oct_update               C=145.0 M=89 collapsed=True
    seq   7595  contradiction_detected   
    seq   7596  collapse_detected        C=145.0 M=89
    seq   7597  rebirth_planned          
    seq   7598  canon_ratified           text=If a component needs a permission, a schedule, or a tool call to do its job, it 
>>> seq   7599  rebirth_complete         
    seq   7600  loop_jitter              
    seq   7601  oct_update               C=0.0 M=0 collapsed=False
    seq   7602  input                    kind=public-corpus text=patterns repeat patterns repeat patterns repeat
    seq   7603  oct_update               C=13.0 M=2 collapsed=False
    seq   7604  retrieval                
    seq   7605  production_matched       
    seq   7606  goal_pushed              kind=reduce_pattern
    seq   7607  production_matched       
    seq   7608  goal_pushed              kind=seek_novelty
    seq   7609  gate_decision            allowed=True reason=allowed kind=emit
    seq   7610  input                    kind=loop:mythic.long text=safety theory proof safety makes behaviour checkable boundary claims
    seq   7611  gate_decision            allowed=True reason=allowed kind=emit
```

