CREATE TABLE IF NOT EXISTS bestsellers (
    bs_published_date   DATE     NOT NULL,
    list_id             INTEGER  NOT NULL,
    list_name           TEXT     NOT NULL,
    updated             TEXT     NOT NULL,
    title               TEXT     NOT NULL,
    author              TEXT     NOT NULL,
    rank                INTEGER  NOT NULL,
    rank_last_week      INTEGER  NOT NULL,
    weeks_on_list       INTEGER  NOT NULL,

    PRIMARY KEY (bs_published_date, list_id, title, author)
);