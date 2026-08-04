# Metric definitions and attribution caveats

Use these definitions consistently. Inconsistent definitions between cycles produce trend lines
that look like performance changes but are measurement changes, which is worse than no reporting.

## Blended ROAS

Total attributed revenue divided by total ad spend, across all paid channels. "Blended" means it
includes organic-assisted revenue only if the client's analytics attributes it that way — state
which convention is in use.

Blended ROAS is the honest top-line number because it cannot be inflated by channel double-counting.
Platform-reported ROAS summed across platforms almost always exceeds reality, sometimes by 40% or
more, because each platform claims the same conversion. Never sum platform ROAS figures and present
the result as blended.

## Attributed revenue

Revenue the client's analytics assigns to marketing activity. Always state the attribution model
and window when reporting it. A change from last-click to data-driven attribution can move this
number 30% with no change in actual performance.

When platform-reported and analytics-reported revenue disagree, report both and name the gap.
Choosing the flattering number is the most common way agency reporting becomes untrustworthy.

## Ad spend

Actual platform spend for the period, from platform exports. Not the budget, not the allocation —
the amount actually spent. Note underspend explicitly; a channel that spent 60% of its allocation
has a delivery problem that a ROAS figure will hide.

## Cost per qualified lead

Ad spend divided by leads the client's sales team accepted as qualified. Requires the client to
send back qualification data. If they do not, report raw cost per lead and state clearly that
qualification data is unavailable — do not silently substitute one for the other.

## Organic sessions and conversions

From `~~web analytics`. Segment organic search separately from direct and referral. Report the
trend over at least three months; single-month organic movement is mostly noise.

## Email and SMS revenue

Revenue attributed to the channel by the platform, which uses a click-and-view window that
overstates. Cross-check against total revenue: if channel-attributed revenue sums above the
client's actual revenue, the windows are overlapping. Report the discrepancy.

Use revenue per recipient rather than open rate as the health metric. Apple Mail Privacy
Protection has made open rate unreliable since 2021 and it inflates rather than degrades, so it
reads as good news while meaning nothing.

## AI citation share

Fraction of a fixed query set where the client appears in the AI-generated answer. Only comparable
across periods if the query set is identical — record the query set in the PRISM brief and reuse it
verbatim. Changing the queries and reporting an improvement is meaningless.

## Churn risk score

Composite of four observable signals. Compute it, but always report the underlying reason rather
than only the score — a number tells the account manager nothing they can act on.

| Signal                          | Weight | High-risk threshold          |
| ------------------------------- | ------ | ---------------------------- |
| Days since last client contact  | 30%    | over 14 days                 |
| ROAS trend over 3 months        | 30%    | declining two months running |
| Payment history                 | 20%    | any failed payment           |
| Unresolved complaints or issues | 20%    | any open over 7 days         |

Score 0–100, where higher is riskier. `low` under 30, `medium` 30–60, `high` above 60.

## Statistical significance floor

Do not draw a conclusion from fewer than 30 conversions or fewer than 14 days of data, whichever
is longer. State when a figure is below the floor. Acting on noise is the single most common
mechanism by which competent agencies destroy accounts.
