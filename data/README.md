# Data

The trip files are too big for GitHub, so they aren't in this repository. Download them into `data/raw/`:

```sh
mkdir -p data/raw
curl -o data/raw/yellow_tripdata_2021-01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2021-01.parquet
curl -o data/raw/fhvhv_tripdata_2021-01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2021-01.parquet
```

| File | Trips | Size |
| --- | ---: | ---: |
| Yellow taxi, January 2021 | 1,369,769 | 22 MB |
| Uber, Lyft and Via, January 2021 | 11,908,468 | 309 MB |

Both come from the [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), which publishes new months regularly and doesn't guarantee that the records are accurate. The city's field definitions are here:

- [Yellow taxi fields](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf)
- [High-volume app fields](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_hvfhs.pdf)
