-- The model's forecasts for the months after the first. The 12-month average is the same for each, so it is not repeated.
create table later_forecasts (
  version_id   integer not null references model_versions on delete cascade,
  crime_type   text,                                  -- empty for all types together
  has_forecast boolean not null default true check (has_forecast),
  square_id    integer not null references squares,
  month        date not null check (extract(day from month) = 1),
  model        double precision not null check (model >= 0),
  unique nulls not distinct (version_id, crime_type, square_id, month),
  -- As in forecasts: only a type marked as having a forecast can have one, so never drugs or weapons.
  foreign key (version_id, crime_type, has_forecast) references crime_types (version_id, name, has_forecast) on delete cascade
);
grant select on later_forecasts to lantern_app;
