SELECT
    comparison,
    COUNT(*) AS gene_rows,
    COUNT(DISTINCT gene) AS distinct_genes,
    COUNT(*) FILTER (
        WHERE NULLIF(TRIM(padj), '') IS NOT NULL
          AND CAST(NULLIF(TRIM(padj), '') AS FLOAT) < 0.05
    ) AS rows_adjusted_p_below_0_05,
    AVG(baseMean) AS mean_base_expression,
    MIN(CAST(NULLIF(TRIM(padj), '') AS FLOAT)) AS minimum_adjusted_p_value
FROM "DEG"
GROUP BY comparison
ORDER BY comparison;
