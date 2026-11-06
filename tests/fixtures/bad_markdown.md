# Negative Fixture: Retired Model & Markdown Corruption

This fixture intentionally contains `gemini-2.5-flash`, empty bold ****, **— Leading Em Dash**, and raw citation [668, 675].

See also [local hardcoded path](file:///usr/local/google/home/developer/secret.md) and [missing file](./does_not_exist_anywhere.md).

Bad GFM math escapes: $\text{Context \& Skills}$, $95\%$, $x \in \{0, 1\}$, $n\_features$, $\|w\|_2$, $1\,000$, $\$100$, $x_2 \in$, and $frac{1}{2}$.

Bad currency collision: ($249) vs ($1,299) and Min-Max ($$) scaling.

Bad raw HTML tag: (ARRAY<FLOAT64>) and <what>.

| Col A | Col B |
| :--- | :--- |
| `a | b` | $\pi_\theta(y | x)$ |

> [!INVALID]
> Invalid alert type

```mermaid
flowchart LR
    A["Spark Array<Double>"] --> B[Unquoted (parens)]
```
