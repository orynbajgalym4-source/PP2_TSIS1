-- Старая функция из практики 8 (обновлена под новую схему)
CREATE OR REPLACE FUNCTION get_contacts_by_pattern(p text)
RETURNS TABLE(name VARCHAR, phone_number VARCHAR, type VARCHAR, email VARCHAR) AS $$
BEGIN
    RETURN QUERY
    SELECT c.name, ph.phone_number, ph.type, c.email
    FROM contacts c
    JOIN phones ph ON ph.contact_id = c.contact_id
    WHERE c.name ILIKE '%' || p || '%'
       OR ph.phone_number ILIKE '%' || p || '%';
END;
$$ LANGUAGE plpgsql;

-- Старая функция пагинации
CREATE OR REPLACE FUNCTION get_contacts_paginated(lim INT, off INT)
RETURNS TABLE(name VARCHAR, email VARCHAR, phone_number VARCHAR, group_name VARCHAR) AS $$
BEGIN
    RETURN QUERY
    SELECT c.name, c.email,
           (SELECT ph.phone_number FROM phones ph WHERE ph.contact_id = c.contact_id LIMIT 1),
           g.group_name
    FROM contacts c
    LEFT JOIN groups g ON g.group_id = c.group_id
    ORDER BY c.contact_id
    LIMIT lim OFFSET off;
END;
$$ LANGUAGE plpgsql;

-- НОВАЯ: продвинутый поиск с фильтром по группе, email, сортировкой и пагинацией
CREATE OR REPLACE FUNCTION search_contacts(
    p_group_id INT,
    p_email    TEXT,
    p_sort     TEXT,
    p_limit    INT,
    p_offset   INT
)
RETURNS TABLE(name VARCHAR, email VARCHAR, phone_number VARCHAR, group_name VARCHAR) AS $$
DECLARE
    v_sort TEXT;
BEGIN
    -- Whitelist: только допустимые колонки для сортировки
    v_sort := CASE p_sort
        WHEN 'birthday'    THEN 'c.birthday'
        WHEN 'contact_id'  THEN 'c.contact_id'
        ELSE 'c.name'
    END;

    RETURN QUERY EXECUTE format(
        'SELECT DISTINCT c.name, c.email,
                (SELECT ph.phone_number FROM phones ph WHERE ph.contact_id = c.contact_id LIMIT 1),
                g.group_name
         FROM contacts c
         LEFT JOIN groups g ON g.group_id = c.group_id
         WHERE ($1 IS NULL OR c.group_id = $1)
           AND ($2 IS NULL OR c.email ILIKE ''%%'' || $2 || ''%%'')
         ORDER BY %s
         LIMIT $3 OFFSET $4',
        v_sort
    ) USING p_group_id, p_email, p_limit, p_offset;
END;
$$ LANGUAGE plpgsql;
