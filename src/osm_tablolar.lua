-- osm2pgsql ayar dosyası
-- OSM verisinden üç tablo üretir: poi, adres, yol.
-- Tüm koordinatlar EPSG:4326 (enlem/boylam) olarak saklanır.

local tables = {}

-- POI: eczane, market, banka gibi ilgi noktaları
tables.poi = osm2pgsql.define_table({
    name = 'poi',
    ids = { type = 'any', type_column = 'osm_type', id_column = 'osm_id' },
    columns = {
        { column = 'version', type = 'int' },
        { column = 'ts', sql_type = 'timestamptz' },
        { column = 'ana_kategori', type = 'text' },  -- amenity, shop, tourism...
        { column = 'kategori', type = 'text' },      -- pharmacy, supermarket...
        { column = 'name', type = 'text' },
        { column = 'brand', type = 'text' },
        { column = 'addr_street', type = 'text' },
        { column = 'addr_housenumber', type = 'text' },
        { column = 'addr_district', type = 'text' },
        { column = 'addr_postcode', type = 'text' },
        { column = 'phone', type = 'text' },
        { column = 'opening_hours', type = 'text' },
        { column = 'tags', type = 'jsonb' },
        { column = 'geom', type = 'point', projection = 4326, not_null = true },
    }
})

-- Adres: kapı numarası olan kayıtlar (bina, giriş, nokta)
tables.adres = osm2pgsql.define_table({
    name = 'adres',
    ids = { type = 'any', type_column = 'osm_type', id_column = 'osm_id' },
    columns = {
        { column = 'version', type = 'int' },
        { column = 'ts', sql_type = 'timestamptz' },
        { column = 'street', type = 'text' },
        { column = 'housenumber', type = 'text' },
        { column = 'neighbourhood', type = 'text' },
        { column = 'district', type = 'text' },
        { column = 'postcode', type = 'text' },
        { column = 'geom', type = 'point', projection = 4326, not_null = true },
    }
})

-- Yol: highway etiketi olan çizgiler
tables.yol = osm2pgsql.define_table({
    name = 'yol',
    ids = { type = 'way', id_column = 'osm_id' },
    columns = {
        { column = 'version', type = 'int' },
        { column = 'ts', sql_type = 'timestamptz' },
        { column = 'highway', type = 'text' },
        { column = 'name', type = 'text' },
        { column = 'ref', type = 'text' },
        { column = 'oneway', type = 'text' },
        { column = 'maxspeed', type = 'text' },
        { column = 'geom', type = 'linestring', projection = 4326, not_null = true },
    }
})

-- POI sayılacak ana kategoriler, öncelik sırasıyla
-- leisure alınmadı: çoğu park, saha ve bahçe, işletme değil
local POI_ANAHTARLARI = { 'amenity', 'shop', 'healthcare', 'tourism', 'office', 'craft' }

-- POI olarak saymadığımız amenity değerleri (nokta ilgi alanı değiller)
local POI_DISI = {
    parking = true, parking_space = true, bench = true, waste_basket = true,
    shelter = true, bicycle_parking = true, motorcycle_parking = true,
    drinking_water = true, recycling = true, vending_machine = true,
}

local function zaman(object)
    if object.timestamp then
        return os.date('!%Y-%m-%dT%H:%M:%SZ', object.timestamp)
    end
    return nil
end

local function poi_kategorisi(tags)
    for _, anahtar in ipairs(POI_ANAHTARLARI) do
        local deger = tags[anahtar]
        if deger then
            if anahtar == 'amenity' and POI_DISI[deger] then
                return nil, nil
            end
            return anahtar, deger
        end
    end
    return nil, nil
end

local function kaydet(object, geom)
    local tags = object.tags

    local ana, kat = poi_kategorisi(tags)
    if ana then
        tables.poi:insert({
            version = object.version,
            ts = zaman(object),
            ana_kategori = ana,
            kategori = kat,
            name = tags.name,
            brand = tags.brand,
            addr_street = tags['addr:street'],
            addr_housenumber = tags['addr:housenumber'],
            addr_district = tags['addr:district'],
            addr_postcode = tags['addr:postcode'],
            phone = tags.phone or tags['contact:phone'],
            opening_hours = tags.opening_hours,
            tags = tags,
            geom = geom,
        })
    end

    if tags['addr:housenumber'] then
        tables.adres:insert({
            version = object.version,
            ts = zaman(object),
            street = tags['addr:street'],
            housenumber = tags['addr:housenumber'],
            neighbourhood = tags['addr:neighbourhood'],
            district = tags['addr:district'],
            postcode = tags['addr:postcode'],
            geom = geom,
        })
    end
end

function osm2pgsql.process_node(object)
    kaydet(object, object:as_point())
end

function osm2pgsql.process_way(object)
    local tags = object.tags

    -- area=yes olan highway kayıtları meydan gibi alanlardır, yol sayılmaz
    if tags.highway and tags.area ~= 'yes' then
        tables.yol:insert({
            version = object.version,
            ts = zaman(object),
            highway = tags.highway,
            name = tags.name,
            ref = tags.ref,
            oneway = tags.oneway,
            maxspeed = tags.maxspeed,
            geom = object:as_linestring(),
        })
    end

    -- Bina veya alan olarak çizilmiş POI ve adresleri merkez noktasıyla al
    if object.is_closed then
        kaydet(object, object:as_polygon():centroid())
    end
end
