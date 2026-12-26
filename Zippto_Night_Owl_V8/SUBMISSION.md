# Competition submission

## Three lines for the form

I measured whether midnight delivery pays for itself and whether a fee waiver builds repeat demand across four cities.  
I used DuckDB, Pandas, SciPy and Streamlit to verify 12 answers and build a 2D/3D simulator for delivery volume, fees and rider costs.  
Night orders lost INR 21.52 each. I would test a minimum basket and measure retention after the waiver ends.

## Walkthrough

**Why were 3,702 rows removed as duplicates?** The 1,133 exact copies were only part of the problem. Another 2,569 events reused IDs with alternate city and clock representations. I converted UTC to IST before classifying the hour, checked that repeated IDs represented the same instant and separated refunds before linking them back to deliveries.

**How did you calculate margin?** The sheet gives 22% of gross GMV after discounts plus delivery fees. Night revenue of INR 3,336,581.57 less rider, packaging and 896 store-night charges gives INR -631,513.43. Dividing by 29,343 night deliveries gives INR -21.52 each. The calendar retains idle costs even though every enabled night in this sample had deliveries.

**Could the experiment be misleading?** Signup age differed between arms. Adjusting for this, city and prior day orders leaves the frequency effect near 0.097 additional orders per assignee. The initial lift faded. More users ordered in distinct weeks, but the difference in activity in the last four weeks was only 0.26 percentage points with a 95% interval from -0.47 to +0.99 points. There is no observation after the incentive ends. Shared fixed costs also make allocated margin an imperfect estimate of incremental profit.

## Required links

Follow DEPLOYMENT.md. Verify the creation date of the new public GitHub repository, open the deployed dashboard without a login, and open reports/Final_Report.pdf from the public repository. Its first page is the CFO memo. Check all three links before locking the form.
