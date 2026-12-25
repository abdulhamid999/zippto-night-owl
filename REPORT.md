# Zippto | Night Owl decision memo

**To the CFO · 23 November 2026 · Eight weeks since launch**

**Restore the ₹25 delivery fee and pause expansion.** Test a smaller overnight footprint in Hyderabad and Gurugram. Keep Bengaluru and Mumbai open for a paid-delivery trial before renewing all sites.

1. **Nights lost ₹6.32 lakh.** The 29,343 deliveries earned ₹48.71 each before store costs. At ₹70.23 each, overnight overhead turned this into a ₹21.52 loss. With the current mix, a store needs about 48 orders per night to cover ₹2,300. It averages 33.
2. **The losses are concentrated.** Hyderabad and Gurugram account for about 84% of the deficit. Bengaluru is just ₹1.77 short per delivery. A blanket shutdown could sacrifice profitable orders if leases or staffing costs continue.
3. **The waiver bought volume at a loss.** Free delivery increased orders per assigned user by 14.9%, but reduced variable contribution by ₹12.48 per user (95% interval ₹10.80–₹14.16 loss). The week-eight frequency gap was effectively zero.

**Next decision.** Run a four-week trial by matched store areas. Track total contribution including daytime orders, on-time delivery and repeat use. Expand only if fully loaded contribution stays positive. Check which staffing costs can actually be avoided before closing locations.

**Risks.** Consolidation can lengthen delivery times. Eight weeks cannot establish long-term habits. The fee experiment measures pricing effects and cannot establish the value of opening versus staying closed.

## Audit trail

| Stage or issue   |   Rows |
|:-----------------|-------:|
| raw              | 340249 |
| utc              | 102224 |
| city_fixes       | 102359 |
| duplicates       |   3702 |
| unique           | 336547 |
| tests            |    900 |
| non_test         | 335647 |
| cancelled        |   8661 |
| refund_rows      |  10005 |
| delivered        | 316981 |
| unmatched        |      0 |
| empty_nights     |      0 |
| post             | 173726 |

UTC rows end in Z. Add 330 minutes only to those rows. The app clock is already local. Use the store dimension for city names. Both fixes preserve raw row count. Count UTC before deduplication. Repeated IDs agree on local time. Deduplicate IDs, remove tests, exclude cancellations and attach negative refunds by stripping the -R suffix. No unmatched refunds remain. Count a refunded delivery once. Launch is 28 Sep 2026 IST. Night is [00:00,04:00). On time includes equality.

## Twelve answers

The SQLite orders table contains post-launch deliveries. The audit table retains all-period counts. Assignments includes zero-order users. Values in INR unless indicated.

|   Q | Fields                    | Result                                                                                               | SQLite query                                                                                                                                                                                                                                                                                                                                            |
|----:|:--------------------------|:-----------------------------------------------------------------------------------------------------|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|   1 | delivered                 | 316981                                                                                               | `SELECT delivered FROM audit;`                                                                                                                                                                                                                                                                                                                          |
|   2 | city · net_gmv            | Bengaluru · 32123771.74<br>Mumbai · 29164027.49<br>Gurugram · 17017372.66<br>Hyderabad · 16815852.52 | `SELECT city, ROUND(SUM(gmv-refund),2) AS net_gmv FROM orders GROUP BY city ORDER BY net_gmv DESC;`                                                                                                                                                                                                                                                     |
|   3 | night_pct                 | 16.89                                                                                                | `SELECT ROUND(100*AVG(band='Night'),3) AS night_pct FROM orders;`                                                                                                                                                                                                                                                                                       |
|   4 | band · aov                | Day · 575.3<br>Night · 475.08                                                                        | `SELECT band, ROUND(AVG(gmv),2) AS aov FROM orders GROUP BY band;`                                                                                                                                                                                                                                                                                      |
|   5 | band · on_time_pct        | Day · 66.584<br>Night · 80.312                                                                       | `SELECT band, ROUND(100*AVG(ontime),3) AS on_time_pct FROM orders GROUP BY band;`                                                                                                                                                                                                                                                                       |
|   6 | band · cm                 | Day · 97.174<br>Night · -21.522                                                                      | `SELECT band, ROUND(AVG(revenue-rider-pack-fixed),3) AS cm FROM orders GROUP BY band;`                                                                                                                                                                                                                                                                  |
|   7 | city · cm                 | Hyderabad · -52.143                                                                                  | `SELECT city, ROUND(AVG(cm),3) AS cm FROM orders WHERE band='Night' GROUP BY city ORDER BY cm LIMIT 1;`                                                                                                                                                                                                                                                 |
|   8 | repeat_pct                | 85.716                                                                                               | `WITH users AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE band='Night' GROUP BY customer_id) SELECT ROUND(100*AVG(n>=2),3) AS repeat_pct FROM users;`                                                                                                                                                                                         |
|   9 | band · refund_pct         | Day · 1.81<br>Night · 2.719                                                                          | `SELECT band, ROUND(100*SUM(refund)/SUM(gmv),3) AS refund_pct FROM orders GROUP BY band;`                                                                                                                                                                                                                                                               |
|  10 | duplicates                | 3702                                                                                                 | `SELECT duplicates FROM audit;`                                                                                                                                                                                                                                                                                                                         |
|  11 | utc                       | 102224                                                                                               | `SELECT utc FROM audit;`                                                                                                                                                                                                                                                                                                                                |
|  12 | arm · per_user · lift_pct | control · 0.650129 · 0.0<br>free_delivery · 0.746706 · 14.855                                        | `WITH rates AS (SELECT a.experiment_group AS arm, COUNT(o.customer_id)*1.0/COUNT(DISTINCT a.customer_id) AS rate FROM assignments a LEFT JOIN orders o ON a.customer_id=o.customer_id AND o.band='Night' GROUP BY 1) SELECT arm, ROUND(rate,6) AS per_user, ROUND(100*(rate/(SELECT rate FROM rates WHERE arm='control')-1),3) AS lift_pct FROM rates;` |

## Contribution per delivery

Apply the cost sheet literally. Revenue = 0.22 × (GMV − discount) + fee. Subtract the rider rate by local hour, INR 7 packaging and INR 2,300 per enabled store-night split over its deliveries. The full calendar contributes 896 charges totalling INR 2,060,800. Empty nights would be spread over the same store-week. Refunds reduce net GMV in Q2. The supplied revenue formula excludes refunds. Subtracting 22% of refunded value as a sensitivity lowers night contribution by another INR 2.84 per delivery.

|                        |   orders |    GMV |   discount |   fee |   revenue |   rider |   pack |   fixed |     CM |
|:-----------------------|---------:|-------:|-----------:|------:|----------:|--------:|-------:|--------:|-------:|
| ('Day', 'Bengaluru')   | 48679.00 | 574.42 |      11.70 | 15.00 |    138.80 |   34.81 |   7.00 |    0.00 |  96.98 |
| ('Day', 'Gurugram')    | 25770.00 | 577.50 |      11.88 | 15.00 |    139.44 |   34.81 |   7.00 |    0.00 |  97.63 |
| ('Day', 'Hyderabad')   | 25581.00 | 575.15 |      11.80 | 15.00 |    138.94 |   34.80 |   7.00 |    0.00 |  97.14 |
| ('Day', 'Mumbai')      | 44353.00 | 575.08 |      11.62 | 15.00 |    138.96 |   34.82 |   7.00 |    0.00 |  97.14 |
| ('Night', 'Bengaluru') | 10070.00 | 477.32 |      10.74 | 11.75 |    114.39 |   58.00 |   7.00 |   51.16 |  -1.77 |
| ('Night', 'Gurugram')  |  5239.00 | 471.39 |      10.92 | 11.38 |    112.68 |   58.00 |   7.00 |   98.34 | -50.65 |
| ('Night', 'Hyderabad') |  5061.00 | 478.21 |      11.08 | 11.89 |    114.65 |   58.00 |   7.00 |  101.80 | -52.14 |
| ('Night', 'Mumbai')    |  8973.00 | 472.94 |      10.77 | 11.33 |    113.01 |   58.00 |   7.00 |   57.42 |  -9.41 |

## Does removing the fee pay?

20,902 controls and 21,098 treated. Exact 50:50 split test p=0.341. City balance chi-square p=0.492. Prior eight-week order volume also looks balanced. These checks cannot rule out interference through shared riders or unmeasured differences.

Night outcomes use all assigned users including zeros. Delta = free minus control. Conversion is percent with a delivery, frequency is orders per assignee and AOV is GMV per order. Margin includes allocated costs. Variable excludes shared fixed costs. Two-sided normal tests and 95% intervals use independent users, with user-level ratio linearisation for AOV. Weekly tests are exploratory. Late-early compares weeks 7–8 against 1–2 within each user before comparing arms.

| metric     |     control |       free |        delta |          low |       high |           p |
|:-----------|------------:|-----------:|-------------:|-------------:|-----------:|------------:|
| prior      |   3.4141    |   3.4076   |  -0.0065489  |  -0.064828   |   0.051731 | 0.82568     |
| conversion |  21.175     |  21.528    |   0.3531     |  -0.43074    |   1.1369   | 0.37727     |
| orders     |   0.65013   |   0.74671  |   0.096577   |   0.06696    |   0.12619  | 1.6436e-10  |
| AOV        | 474.54      | 475.54     |   0.99322    |  -4.2066     |   6.193    | 0.70812     |
| margin     |  -5.4058    | -24.577    | -19.171      | -20.5        | -17.842    | 6.9213e-176 |
| variable   |  40.298     |  27.821    | -12.477      | -14.155      | -10.799    | 4.1139e-48  |
| W1         |   0.07937   |   0.1084   |   0.029029   |   0.022236   |   0.035821 | 5.4364e-17  |
| W2         |   0.078892  |   0.10034  |   0.021449   |   0.014909   |   0.02799  | 1.2929e-10  |
| W3         |   0.085111  |   0.095364 |   0.010253   |   0.0036519  |   0.016854 | 0.002332    |
| W4         |   0.079035  |   0.090435 |   0.0114     |   0.005114   |   0.017685 | 0.00037843  |
| W5         |   0.080136  |   0.088302 |   0.0081663  |   0.0018536  |   0.014479 | 0.011229    |
| W6         |   0.081475  |   0.091667 |   0.010192   |   0.0038112  |   0.016573 | 0.001744    |
| W7         |   0.081858  |   0.08797  |   0.0061122  |  -0.00030559 |   0.01253  | 0.061947    |
| W8         |   0.08425   |   0.084226 |  -2.4318e-05 |  -0.0063167  |   0.006268 | 0.99396     |
| late-early |   0.0039231 |  -0.018272 |  -0.022195   |  -0.027894   |  -0.016496 | 2.299e-14   |

The waiver increased frequency but conversion and AOV intervals include zero. The weekly advantage shrank by 0.0222 orders/user from early to late. This is consistent with novelty, though concurrent changes could also explain it. Fixed cost allocation depends on other users’ demand, so use variable contribution for fee policy. Its decline remains clear.

## Daytime behaviour and demand

Mean post-launch daytime deliveries per assigned user and prior-period activity by observed night use

| night   |     users |   day_orders |   prior |
|:--------|----------:|-------------:|--------:|
| False   | 33032.000 |        3.437 |   3.399 |
| True    |  8968.000 |        3.439 |   3.454 |

This is an association. Prior activity and self-selection can explain differences. Randomise access to estimate incremental daytime use.

Forecast for weeks starting 23 Nov, 30 Nov, 7 Dec and 14 Dec is 3,570 night orders each, using the last four weeks’ mean with no policy change. Rolling one-week MAE over weeks 5–8 was 89.1 orders. Four validation points cannot establish seasonality or four-week accuracy. Refit after fee changes.

## AI judgment

AI assisted with the pipeline, SQL, uncertainty estimates and dashboard. An initial exact-row check found only 1,133 repeats and would have missed 2,569 duplicate IDs because city and clock formats varied. Grouping by ID after clock conversion resolved this. Other checks reconcile assignment joins, refund matches and total fixed costs.


## Experiment and forecast checks

All 42,000 assignments were unique and dated 28 September. All observed night fees matched assignment (INR 25 control and zero treated). The analysis retains 33,032 users without night deliveries.

Resampling customers within each arm 2,000 times (seed 2026) gives 95% percentile intervals of 10.16% to 19.72% for frequency lift and INR -14.07 to -10.78 for the change in variable contribution per assignee. Repeated orders stay together. Shared capacity could still link different customers.

Mean absolute errors in orders by weeks ahead. Each forecast freezes the last observation or the trailing two- or four-week mean at its origin, starting after week four.

|   horizon |   origins |   last |   mean2 |   mean4 |
|----------:|----------:|-------:|--------:|--------:|
|         1 |      4.00 |  55.00 |   77.50 |   89.12 |
|         2 |      3.00 |  68.33 |   35.33 |  106.33 |
|         3 |      2.00 |   3.50 |   59.75 |  162.25 |
|         4 |      1.00 |  22.00 |  137.50 |  227.75 |

The original four-week average remains a planning baseline. Only one origin supports a full four-week test. Reassess after any fee change.
