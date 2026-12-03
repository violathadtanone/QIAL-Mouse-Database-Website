SELECT
    COALESCE(NULLIF(TRIM(genotype), ''), 'Not recorded') AS genotype,
    COALESCE(NULLIF(TRIM(sex), ''), 'Not recorded') AS sex,
    COALESCE(NULLIF(TRIM(diet), ''), 'Not recorded') AS diet,
    COALESCE(NULLIF(TRIM(lifestyle), ''), 'Not recorded') AS lifestyle,
    COUNT(DISTINCT animal_id) AS animal_count
FROM "Animal"
GROUP BY 1, 2, 3, 4
ORDER BY animal_count DESC, genotype, sex, diet, lifestyle;
