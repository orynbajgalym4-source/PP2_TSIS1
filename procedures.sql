-- Старые процедуры из практики 8 (обновлены под новую схему)

CREATE OR REPLACE PROCEDURE upsert_contact(
    p_name     VARCHAR, p_email    VARCHAR,
    p_birthday DATE,    p_group_id INT,
    p_phone    VARCHAR, p_type     VARCHAR
)
LANGUAGE plpgsql AS $$
DECLARE v_id INT;
BEGIN
    SELECT contact_id INTO v_id FROM contacts WHERE name = p_name;
    IF v_id IS NOT NULL THEN
        UPDATE contacts SET email=p_email, birthday=p_birthday, group_id=p_group_id
        WHERE contact_id = v_id;
    ELSE
        INSERT INTO contacts(name,email,birthday,group_id)
        VALUES (p_name,p_email,p_birthday,p_group_id)
        RETURNING contact_id INTO v_id;
    END IF;
    INSERT INTO phones(contact_id,phone_number,type) VALUES (v_id,p_phone,p_type);
END;
$$;

CREATE OR REPLACE PROCEDURE bulk_insert_contacts(
    p_names VARCHAR[], p_phones VARCHAR[], p_types VARCHAR[]
)
LANGUAGE plpgsql AS $$
DECLARE i INT; v_id INT;
BEGIN
    FOR i IN 1..array_length(p_names,1) LOOP
        SELECT contact_id INTO v_id FROM contacts WHERE name = p_names[i];
        IF v_id IS NULL THEN
            INSERT INTO contacts(name) VALUES (p_names[i]) RETURNING contact_id INTO v_id;
        END IF;
        INSERT INTO phones(contact_id,phone_number,type) VALUES (v_id,p_phones[i],p_types[i]);
    END LOOP;
END;
$$;

CREATE OR REPLACE PROCEDURE delete_contact_by_identity(p_val VARCHAR)
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM contacts WHERE name = p_val;
    DELETE FROM contacts WHERE contact_id IN (
        SELECT contact_id FROM phones WHERE phone_number = p_val
    );
END;
$$;

-- НОВАЯ: добавить телефон к существующему контакту
CREATE OR REPLACE PROCEDURE add_phone(p_name VARCHAR, p_phone VARCHAR, p_type VARCHAR)
LANGUAGE plpgsql AS $$
DECLARE v_id INT;
BEGIN
    SELECT contact_id INTO v_id FROM contacts WHERE name = p_name;
    IF v_id IS NULL THEN
        RAISE EXCEPTION 'Contact "%" not found', p_name;
    END IF;
    INSERT INTO phones(contact_id,phone_number,type) VALUES (v_id,p_phone,p_type);
END;
$$;

-- НОВАЯ: переместить контакт в группу (создать группу если не существует)
CREATE OR REPLACE PROCEDURE move_to_group(p_name VARCHAR, p_group VARCHAR)
LANGUAGE plpgsql AS $$
DECLARE v_gid INT;
BEGIN
    SELECT group_id INTO v_gid FROM groups WHERE group_name = p_group;
    IF v_gid IS NULL THEN
        INSERT INTO groups(group_name) VALUES (p_group) RETURNING group_id INTO v_gid;
    END IF;
    UPDATE contacts SET group_id = v_gid WHERE name = p_name;
END;
$$;
