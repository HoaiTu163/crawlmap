import streamlit as st
import osmnx as ox
import folium
from streamlit_folium import st_folium
import pandas as pd
import warnings
import geopandas as gpd
from shapely.geometry import LineString, Point
import numpy as np
from datetime import datetime
import json
import os
from pathlib import Path
import hashlib

warnings.filterwarnings('ignore')

class HCMTrafficMap:
    def __init__(self):
        ox.settings.use_cache = True
        ox.settings.log_console = False
        ox.settings.timeout = 300  # Tăng timeout
        
        # Thư mục cache
        self.cache_dir = Path("./osm_cache")
        self.cache_dir.mkdir(exist_ok=True)
        
        # Định nghĩa các khu vực
        self.areas = {
            "Trung tâm Quận 1": {
                "bbox": (10.79, 10.76, 106.70, 106.69),
                "description": "Khu vực trung tâm Quận 1 nhỏ (nhanh)",
                "center": (10.775, 106.700)
            },
            "Quận 1 mở rộng": {
                "bbox": (10.81, 10.75, 106.73, 106.68),
                "description": "Khu vực Quận 1 mở rộng",
                "center": (10.780, 106.705)
            },
            "Quận 3": {
                "bbox": (10.78, 10.76, 106.68, 106.66),
                "description": "Khu vực Quận 3",
                "center": (10.770, 106.670)
            },
            "Quận 5": {
                "bbox": (10.77, 10.75, 106.67, 106.65),
                "description": "Khu vực Quận 5 (Chợ Lớn)",
                "center": (10.760, 106.660)
            },
            "Quận 1 & 3": {
                "bbox": (10.80, 10.76, 106.71, 106.67),
                "description": "Khu vực Quận 1 và 3",
                "center": (10.780, 106.690)
            },
            "Khu vực trung tâm TP.HCM": {
                "bbox": (10.82, 10.74, 106.74, 106.64),
                "description": "Khu vực trung tâm rộng hơn (có thể tải chậm)",
                "center": (10.780, 106.700)
            }
        }
        
        # Các điểm mốc quan trọng (cập nhật thêm)
        self.landmarks = {
            "Bưu điện TP.HCM": (10.7794, 106.6994),
            "Nhà thờ Đức Bà": (10.7798, 106.6991),
            "Dinh Độc Lập": (10.7774, 106.6953),
            "Chợ Bến Thành": (10.7725, 106.6980),
            "Bến Nhà Rồng": (10.7687, 106.7063),
            "Cầu Phú Mỹ": (10.7296, 106.7241),
            "Sân bay Tân Sơn Nhất": (10.8188, 106.6590),
            "Đại học Bách Khoa": (10.8808, 106.8042),
            "Đại học Khoa học Tự nhiên": (10.7628, 106.6825),
            "Đại học Kinh tế TP.HCM": (10.7637, 106.6824),
            "Bệnh viện Chợ Rẫy": (10.7586, 106.6572),
            "Bệnh viện Nhi Đồng 1": (10.7879, 106.7019),
            "Bệnh viện Nhi Đồng 2": (10.8027, 106.6633),
            "Trung tâm Thương mại Vincom": (10.7822, 106.7004),
            "Crescent Mall": (10.7290, 106.7221),
            "Đại học RMIT": (10.7298, 106.6935),
            "Landmark 81": (10.7967, 106.7215),
            "Tòa nhà Bitexco": (10.7719, 106.7041),
            "Công viên 23/9": (10.7692, 106.6958),
            "Công viên Tao Đàn": (10.7747, 106.6908)
        }
        
        # Danh mục địa điểm cần crawl
        self.poi_categories = {
            "education": {
                "tags": {"amenity": ["university", "college", "school"]},
                "icon": "graduation-cap",
                "color": "blue"
            },
            "health": {
                "tags": {"amenity": ["hospital", "clinic", "pharmacy"]},
                "icon": "hospital",
                "color": "red"
            },
            "transport": {
                "tags": {"amenity": ["bus_station", "taxi"], "railway": ["station"]},
                "icon": "bus",
                "color": "green"
            },
            "shopping": {
                "tags": {"shop": ["mall", "supermarket", "department_store"]},
                "icon": "shopping-cart",
                "color": "orange"
            },
            "food": {
                "tags": {"amenity": ["restaurant", "cafe", "fast_food"]},
                "icon": "cutlery",
                "color": "purple"
            },
            "entertainment": {
                "tags": {"amenity": ["cinema", "theatre"], "tourism": ["attraction"]},
                "icon": "film",
                "color": "pink"
            },
            "government": {
                "tags": {"amenity": ["townhall", "police", "post_office", "courthouse"]},
                "icon": "university",
                "color": "darkblue"
            },
            "financial": {
                "tags": {"amenity": ["bank", "atm"]},
                "icon": "money",
                "color": "darkgreen"
            },
            "religious": {
                "tags": {"amenity": ["place_of_worship"]},
                "icon": "church",
                "color": "gray"
            }
        }
        
        # Loại mạng lưới
        self.network_types = {
            "Xe ô tô": "drive",
            "Đi bộ": "walk",
            "Xe đạp": "bike",
            "Tất cả": "all"
        }
    
    def _get_cache_key(self, area_name, data_type="roads"):
        """Tạo key cache từ tên khu vực và loại dữ liệu"""
        key_str = f"{area_name}_{data_type}"
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _load_from_cache(self, cache_key):
        """Tải dữ liệu từ cache"""
        cache_file = self.cache_dir / f"{cache_key}.json"
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return None
        return None
    
    def _save_to_cache(self, cache_key, data):
        """Lưu dữ liệu vào cache"""
        cache_file = self.cache_dir / f"{cache_key}.json"
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except:
            return False
    
    @st.cache_data(show_spinner="🔄 Tải dữ liệu bản đồ...", ttl=3600)
    def load_roads(_self, area_name="Trung tâm Quận 1", network_type="drive", add_landmarks=True, use_cache=True):
        """Tải dữ liệu đường từ OSM với nhiều tùy chọn"""
        try:
            if area_name not in _self.areas:
                area_name = "Trung tâm Quận 1"
            
            bbox = _self.areas[area_name]["bbox"]
            north, south, east, west = bbox
            
            # Kiểm tra cache
            cache_key = _self._get_cache_key(area_name, f"roads_{network_type}")
            if use_cache:
                cached_data = _self._load_from_cache(cache_key)
                if cached_data:
                    st.info(f"📁 Đang tải dữ liệu từ cache: {area_name}")
                    # Chuyển đổi từ GeoJSON sang GeoDataFrame
                    edges = gpd.GeoDataFrame.from_features(cached_data['features'])
                    
                    if add_landmarks:
                        landmarks_data = _self._get_landmarks_in_area(bbox)
                        return edges, landmarks_data
                    return edges, None
            
            st.info(f"🌐 Đang tải dữ liệu từ OSM: {area_name}")
            
            # Tải đồ thị đường
            try:
                G = ox.graph_from_bbox(
                    north=north,
                    south=south,
                    east=east,
                    west=west,
                    network_type=network_type,
                    simplify=True,
                    truncate_by_edge=True,
                    clean_periphery=True,
                    custom_filter=None
                )
                
                # Nếu đồ thị quá lớn, giới hạn lại
                if len(G.edges) > 2000:
                    st.warning(f"Đồ thị có {len(G.edges)} cạnh. Đang rút gọn...")
                    G = ox.utils_graph.get_largest_component(G)
                
                nodes, edges = ox.graph_to_gdfs(G)
                
                # Thêm thông tin bổ sung
                edges['area'] = area_name
                edges['network_type'] = network_type
                edges['download_date'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                # Đảm bảo có cột name
                if 'name' not in edges.columns:
                    edges['name'] = 'Đường không tên'
                
                # Lưu vào cache
                if use_cache:
                    edges_geojson = json.loads(edges.to_json())
                    cache_data = {
                        'metadata': {
                            'area_name': area_name,
                            'network_type': network_type,
                            'download_date': edges['download_date'].iloc[0],
                            'total_roads': len(edges)
                        },
                        'features': edges_geojson['features']
                    }
                    _self._save_to_cache(cache_key, cache_data)
                    st.success(f"✅ Đã lưu vào cache: {len(edges)} tuyến đường")
                
                # Thêm điểm mốc nếu được yêu cầu
                if add_landmarks:
                    landmarks_data = _self._get_landmarks_in_area(bbox)
                    return edges, landmarks_data
                
                return edges, None
                
            except Exception as osm_error:
                st.warning(f"Không thể tải dữ liệu từ OSM: {str(osm_error)[:100]}")
                return _self._create_sample_data(), None
            
        except Exception as e:
            st.warning(f"Lỗi khi tải dữ liệu: {str(e)[:100]}")
            return _self._create_sample_data(), None
    
    def crawl_pois(self, area_name="Trung tâm Quận 1", categories=None, use_cache=True):
        """Crawl các điểm địa điểm từ OSM"""
        if area_name not in self.areas:
            area_name = "Trung tâm Quận 1"
        
        if categories is None:
            categories = list(self.poi_categories.keys())
        
        bbox = self.areas[area_name]["bbox"]
        north, south, east, west = bbox
        
        all_pois = []
        
        for category in categories:
            if category not in self.poi_categories:
                continue
            
            # Kiểm tra cache cho category này
            cache_key = self._get_cache_key(f"{area_name}_pois_{category}")
            if use_cache:
                cached_data = self._load_from_cache(cache_key)
                if cached_data:
                    st.info(f"📁 Đang tải POIs từ cache: {category}")
                    all_pois.extend(cached_data)
                    continue
            
            st.info(f"🌐 Đang crawl POIs: {category}")
            
            try:
                # Lấy dữ liệu POIs từ OSM
                tags = self.poi_categories[category]["tags"]
                
                # Sử dụng graph_from_bbox với custom_filter để lấy POIs
                # Note: OSMnx chủ yếu cho network, nên chúng ta dùng phương pháp khác
                # Sử dụng overpass API thông qua ox.features
                pois = ox.features.features_from_bbox(
                    north=north,
                    south=south,
                    east=east,
                    west=west,
                    tags=tags
                )
                
                if not pois.empty:
                    # Chuyển đổi và làm sạch dữ liệu
                    pois = pois.reset_index()
                    pois['category'] = category
                    pois['icon'] = self.poi_categories[category]["icon"]
                    pois['color'] = self.poi_categories[category]["color"]
                    
                    # Giữ chỉ các cột cần thiết
                    if 'name' in pois.columns:
                        pois['name'] = pois['name'].fillna(f"{category.capitalize()} không tên")
                    else:
                        pois['name'] = f"{category.capitalize()} không tên"
                    
                    # Lưu vào cache
                    if use_cache:
                        pois_dict = pois[['name', 'category', 'icon', 'color', 'geometry']].to_dict('records')
                        self._save_to_cache(cache_key, pois_dict)
                        st.success(f"✅ Đã lưu {len(pois)} POIs vào cache: {category}")
                    
                    all_pois.extend(pois.to_dict('records'))
                    
            except Exception as e:
                st.warning(f"Không thể crawl POIs cho {category}: {str(e)[:100]}")
                continue
        
        # Tạo GeoDataFrame từ danh sách POIs
        if all_pois:
            # Tạo DataFrame từ dict
            df = pd.DataFrame(all_pois)
            
            # Chuyển đổi geometry từ dict sang shapely geometry
            def parse_geometry(geom_dict):
                if isinstance(geom_dict, dict) and 'coordinates' in geom_dict:
                    try:
                        # Giả sử geometry là Point
                        coords = geom_dict['coordinates']
                        if geom_dict['type'] == 'Point':
                            return Point(coords[0], coords[1])
                    except:
                        pass
                return None
            
            df['geometry'] = df['geometry'].apply(parse_geometry)
            df = df.dropna(subset=['geometry'])
            
            if not df.empty:
                gdf = gpd.GeoDataFrame(df, geometry='geometry', crs='EPSG:4326')
                return gdf
        
        return gpd.GeoDataFrame()
    
    def load_cached_pois(self, area_name="Trung tâm Quận 1"):
        """Tải tất cả POIs đã cache cho một khu vực"""
        all_pois = []
        
        for category in self.poi_categories.keys():
            cache_key = self._get_cache_key(f"{area_name}_pois_{category}")
            cached_data = self._load_from_cache(cache_key)
            if cached_data:
                all_pois.extend(cached_data)
        
        if all_pois:
            # Tạo DataFrame từ dict
            df = pd.DataFrame(all_pois)
            
            # Chuyển đổi geometry từ dict sang shapely geometry
            def parse_geometry(geom_dict):
                if isinstance(geom_dict, dict) and 'coordinates' in geom_dict:
                    try:
                        coords = geom_dict['coordinates']
                        if geom_dict['type'] == 'Point':
                            return Point(coords[0], coords[1])
                    except:
                        pass
                return None
            
            if 'geometry' in df.columns:
                df['geometry'] = df['geometry'].apply(parse_geometry)
                df = df.dropna(subset=['geometry'])
                
                if not df.empty:
                    gdf = gpd.GeoDataFrame(df, geometry='geometry', crs='EPSG:4326')
                    return gdf
        
        return gpd.GeoDataFrame()
    
    def _get_landmarks_in_area(self, bbox):
        """Lấy các điểm mốc trong khu vực"""
        north, south, east, west = bbox
        landmarks_in_area = {}
        
        for name, (lat, lon) in self.landmarks.items():
            if south <= lat <= north and west <= lon <= east:
                landmarks_in_area[name] = (lat, lon)
        
        return landmarks_in_area
    
    def _create_sample_data(self):
        """Tạo dữ liệu mẫu nhỏ để demo"""
        num_roads = 9
        
        # Tạo geometry
        geometries = [
            LineString([(106.699, 10.775), (106.700, 10.776), (106.701, 10.777)]),
            LineString([(106.701, 10.774), (106.702, 10.775), (106.703, 10.775)]),
            LineString([(106.698, 10.773), (106.699, 10.774), (106.700, 10.774)]),
            LineString([(106.697, 10.772), (106.698, 10.773), (106.699, 10.773)]),
            LineString([(106.700, 10.776), (106.700, 10.775), (106.701, 10.774)]),
            LineString([(106.699, 10.775), (106.700, 10.774), (106.701, 10.773)]),
            LineString([(106.702, 10.776), (106.703, 10.775), (106.704, 10.774)]),
            LineString([(106.695, 10.771), (106.696, 10.772), (106.697, 10.773)]),
            LineString([(106.698, 10.777), (106.699, 10.776), (106.700, 10.775)])
        ]
        
        # Tạo GeoDataFrame
        gdf = gpd.GeoDataFrame(
            {
                'name': [
                    'Đường Lê Lợi', 'Đường Nguyễn Huệ', 'Đường Hàm Nghi',
                    'Đường Pasteur', 'Đường Lý Tự Trọng', 'Đường Đồng Khởi',
                    'Đường Nguyễn Du', 'Đường Hai Bà Trưng', 'Đường Tôn Đức Thắng'
                ],
                'highway': ['primary', 'primary', 'secondary', 'tertiary', 
                           'primary', 'primary', 'secondary', 'tertiary', 'primary'],
                'length': [150.5, 120.3, 89.7, 75.2, 110.8, 95.3, 135.6, 68.9, 142.1],
                'area': ['Trung tâm Quận 1'] * num_roads,
                'network_type': ['drive'] * num_roads,
                'download_date': [datetime.now().strftime("%Y-%m-%d %H:%M:%S")] * num_roads,
                'geometry': geometries
            },
            crs='EPSG:4326'
        )
        
        return gdf
    
    def load_custom_data(self, file):
        """Tải dữ liệu từ file upload"""
        try:
            if file.name.endswith('.geojson') or file.name.endswith('.json'):
                gdf = gpd.read_file(file)
            elif file.name.endswith('.csv'):
                df = pd.read_csv(file)
                if all(col in df.columns for col in ['lat1', 'lon1', 'lat2', 'lon2']):
                    geometries = []
                    for _, row in df.iterrows():
                        geometries.append(LineString([
                            (row['lon1'], row['lat1']),
                            (row['lon2'], row['lat2'])
                        ]))
                    gdf = gpd.GeoDataFrame(df, geometry=geometries, crs='EPSG:4326')
                else:
                    raise ValueError("CSV cần có cột: lat1, lon1, lat2, lon2")
            else:
                raise ValueError("Định dạng file không được hỗ trợ")
            
            return gdf, None
            
        except Exception as e:
            st.error(f"Lỗi khi đọc file: {e}")
            return None, None
    
    def _clean_name(self, name):
        """Làm sạch tên đường"""
        if pd.isna(name):
            return 'Đường không tên'
        
        if isinstance(name, list):
            if len(name) > 0:
                first_name = name[0]
                if pd.isna(first_name):
                    return 'Đường không tên'
                return str(first_name).strip()
            else:
                return 'Đường không tên'
        
        try:
            name_str = str(name)
            if name_str.strip() == '' or name_str.lower() in ['nan', 'none', 'null']:
                return 'Đường không tên'
            return name_str.strip()
        except:
            return 'Đường không tên'
    
    def _clean_highway(self, highway):
        """Làm sạch loại đường"""
        if pd.isna(highway):
            return 'unclassified'
        
        if isinstance(highway, list):
            if len(highway) > 0:
                first_type = highway[0]
                if pd.isna(first_type):
                    return 'unclassified'
                return str(first_type).strip()
            else:
                return 'unclassified'
        
        try:
            return str(highway).strip()
        except:
            return 'unclassified'
    
    def clean_edges_data(self, edges):
        """Làm sạch và chuẩn hóa dữ liệu edges"""
        if edges is None or len(edges) == 0:
            return edges
        
        edges_clean = edges.copy()
        
        if 'name' not in edges_clean.columns:
            edges_clean['name'] = 'Đường không tên'
        
        if 'highway' not in edges_clean.columns:
            edges_clean['highway'] = 'unclassified'
        
        edges_clean['name_clean'] = edges_clean['name'].apply(lambda x: self._clean_name(x))
        edges_clean['highway_clean'] = edges_clean['highway'].apply(lambda x: self._clean_highway(x))
        
        if 'length' not in edges_clean.columns:
            try:
                edges_clean['length'] = edges_clean.geometry.length * 100000
            except:
                edges_clean['length'] = 0
        
        return edges_clean
    
    def create_traffic_map(self, edges, landmarks=None, pois=None, title="Bản đồ TP.HCM"):
        """Tạo bản đồ từ dữ liệu edges, landmarks và POIs"""
        if edges is None or len(edges) == 0:
            st.error("Không có dữ liệu đường")
            return None
        
        # Sử dụng dữ liệu đã làm sạch
        edges_clean = self.clean_edges_data(edges)
        
        # Tạo bản đồ với tâm là trung bình các đường
        try:
            center_lat = edges_clean.geometry.centroid.y.mean()
            center_lon = edges_clean.geometry.centroid.x.mean()
        except:
            center_lat, center_lon = 10.78, 106.70
        
        # Tạo bản đồ Folium
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Thêm các layer bản đồ khác
        folium.TileLayer('CartoDB positron').add_to(m)
        folium.TileLayer('CartoDB dark_matter').add_to(m)
        
        # Định nghĩa màu sắc cho các loại đường
        highway_colors = {
            'motorway': '#FF0000',
            'trunk': '#FF4500',
            'primary': '#FFA500',
            'secondary': '#FFFF00',
            'tertiary': '#00FF00',
            'residential': '#0000FF',
            'unclassified': '#808080',
            'service': '#A52A2A',
            'living_street': '#800080'
        }
        
        highway_weights = {
            'motorway': 6,
            'trunk': 5,
            'primary': 4,
            'secondary': 3,
            'tertiary': 2,
            'residential': 2,
            'unclassified': 1,
            'service': 1,
            'living_street': 1
        }
        
        # Giới hạn số lượng đường hiển thị
        max_display = 500
        if len(edges_clean) > max_display:
            display_edges = edges_clean.sample(n=min(max_display, len(edges_clean)), random_state=42)
        else:
            display_edges = edges_clean
        
        # Vẽ các đường
        roads_added = 0
        for idx, row in display_edges.iterrows():
            try:
                highway_type = row.get('highway_clean', 'unclassified')
                if pd.isna(highway_type):
                    highway_type = 'unclassified'
                
                color = highway_colors.get(highway_type, '#808080')
                weight = highway_weights.get(highway_type, 1)
                road_name = row.get('name_clean', 'Đường không tên')
                
                length = row.get('length', 0)
                popup_text = f"""
                <div style="font-family: Arial, sans-serif;">
                    <h4 style="color: #1E90FF;">{road_name}</h4>
                    <b>Loại đường:</b> {highway_type}<br>
                    <b>Chiều dài:</b> {length:.1f}m<br>
                    <b>Khu vực:</b> {row.get('area', 'Không xác định')}<br>
                    <b>Ngày tải:</b> {row.get('download_date', 'Không xác định')}
                </div>
                """
                
                if hasattr(row.geometry, 'coords'):
                    folium.PolyLine(
                        locations=[(lat, lon) for lon, lat in row.geometry.coords],
                        popup=folium.Popup(popup_text, max_width=300),
                        color=color,
                        weight=weight,
                        opacity=0.8,
                        tooltip=road_name,
                        line_cap='round'
                    ).add_to(m)
                    roads_added += 1
                    
            except Exception as e:
                continue
        
        # Thêm các điểm mốc nếu có
        if landmarks:
            for name, (lat, lon) in landmarks.items():
                folium.Marker(
                    location=[lat, lon],
                    popup=f"<b>{name}</b><br>📍 Điểm mốc quan trọng",
                    tooltip=name,
                    icon=folium.Icon(color='red', icon='flag', prefix='fa')
                ).add_to(m)
        
        # Thêm POIs nếu có
        if pois is not None and not pois.empty:
            st.info(f"🎯 Đang thêm {len(pois)} địa điểm vào bản đồ...")
            
            # Giới hạn số lượng POIs hiển thị
            max_pois_display = 100
            if len(pois) > max_pois_display:
                display_pois = pois.sample(n=max_pois_display, random_state=42)
                st.warning(f"Hiển thị {max_pois_display}/{len(pois)} địa điểm")
            else:
                display_pois = pois
            
            for idx, row in display_pois.iterrows():
                try:
                    if row.geometry.geom_type == 'Point':
                        lat = row.geometry.y
                        lon = row.geometry.x
                        
                        name = row.get('name', 'Địa điểm không tên')
                        category = row.get('category', 'unknown')
                        icon = row.get('icon', 'info-circle')
                        color = row.get('color', 'blue')
                        
                        popup_text = f"""
                        <div style="font-family: Arial, sans-serif;">
                            <h4 style="color: {color};">{name}</h4>
                            <b>Loại:</b> {category}<br>
                            <b>Khu vực:</b> {row.get('area', 'Không xác định')}<br>
                        </div>
                        """
                        
                        folium.Marker(
                            location=[lat, lon],
                            popup=folium.Popup(popup_text, max_width=300),
                            tooltip=f"{name} ({category})",
                            icon=folium.Icon(color=color, icon=icon, prefix='fa')
                        ).add_to(m)
                        
                except Exception as e:
                    continue
        
        # Thêm điều khiển layer
        folium.LayerControl().add_to(m)
        
        # Thêm chú thích
        self._add_legend(m, title, pois is not None and not pois.empty)
        
        return m
    
    def _add_legend(self, map_obj, title, show_pois=False):
        """Thêm chú thích vào bản đồ"""
        legend_html = f'''
        <div style="position: fixed; bottom: 50px; left: 50px; 
                    background: white; border: 2px solid grey; 
                    z-index: 9999; font-size: 12px; padding: 10px;
                    border-radius: 8px; width: 350px; box-shadow: 0 0 15px rgba(0,0,0,0.3);">
            <h4 style="margin: 0 0 8px 0; text-align: center; color: #1E90FF;">🗺️ {title}</h4>
            <p style="margin: 4px 0;"><span style="color: #FF0000; font-weight: bold; font-size: 20px;">━</span> Đường cao tốc</p>
            <p style="margin: 4px 0;"><span style="color: #FFA500; font-weight: bold; font-size: 20px;">━</span> Đường chính</p>
            <p style="margin: 4px 0;"><span style="color: #FFFF00; font-weight: bold; font-size: 20px;">━</span> Đường phụ</p>
            <p style="margin: 4px 0;"><span style="color: #00FF00; font-weight: bold; font-size: 20px;">━</span> Đường địa phương</p>
            <p style="margin: 4px 0;"><span style="color: #0000FF; font-weight: bold; font-size: 20px;">━</span> Đường dân cư</p>
        '''
        
        if show_pois:
            legend_html += '''
            <hr style="margin: 8px 0;">
            <p style="margin: 4px 0;"><span style="color: red; font-size: 16px;">📍</span> Điểm mốc quan trọng</p>
            <p style="margin: 4px 0;"><span style="color: blue; font-size: 16px;">🎓</span> Giáo dục</p>
            <p style="margin: 4px 0;"><span style="color: red; font-size: 16px;">🏥</span> Y tế</p>
            <p style="margin: 4px 0;"><span style="color: green; font-size: 16px;">🚌</span> Giao thông</p>
            <p style="margin: 4px 0;"><span style="color: orange; font-size: 16px;">🛒</span> Mua sắm</p>
            '''
        
        legend_html += '''
            <p style="margin: 8px 0 0 0; font-size: 10px; color: #666; text-align: center;">
                📍 Click vào đường/điểm để xem thông tin<br>
                🎯 Biểu tượng đỏ: Điểm mốc quan trọng
            </p>
        </div>
        '''
        
        map_obj.get_root().html.add_child(folium.Element(legend_html))
    
    def get_statistics(self, edges):
        """Lấy thống kê về dữ liệu đường"""
        if edges is None or len(edges) == 0:
            return {}
        
        edges_clean = self.clean_edges_data(edges)
        
        stats = {
            "total_roads": len(edges_clean),
            "area": edges_clean['area'].iloc[0] if 'area' in edges_clean.columns and len(edges_clean) > 0 else "Không xác định",
            "download_date": edges_clean['download_date'].iloc[0] if 'download_date' in edges_clean.columns and len(edges_clean) > 0 else "Không xác định"
        }
        
        try:
            if 'length' in edges_clean.columns:
                stats["total_length"] = edges_clean['length'].sum()
                stats["avg_length"] = edges_clean['length'].mean()
            else:
                stats["total_length"] = 0
                stats["avg_length"] = 0
        except:
            stats["total_length"] = 0
            stats["avg_length"] = 0
        
        try:
            if 'name_clean' in edges_clean.columns:
                unique_names = edges_clean['name_clean'][edges_clean['name_clean'] != 'Đường không tên'].nunique()
                stats["unique_roads"] = unique_names
            else:
                stats["unique_roads"] = 0
        except:
            stats["unique_roads"] = 0
        
        try:
            if 'highway_clean' in edges_clean.columns:
                highway_stats = edges_clean['highway_clean'].value_counts().head(10)
                stats['highway_types'] = highway_stats.to_dict()
            else:
                stats['highway_types'] = {}
        except:
            stats['highway_types'] = {}
        
        return stats
    
    def get_cache_info(self):
        """Lấy thông tin cache"""
        cache_files = list(self.cache_dir.glob("*.json"))
        
        info = {
            "total_files": len(cache_files),
            "files": []
        }
        
        for file in cache_files:
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                if 'metadata' in data:
                    file_info = data['metadata']
                    file_info['filename'] = file.name
                    file_info['size_mb'] = os.path.getsize(file) / (1024 * 1024)
                    info['files'].append(file_info)
                elif isinstance(data, list) and len(data) > 0:
                    # POI cache
                    info['files'].append({
                        'filename': file.name,
                        'size_mb': os.path.getsize(file) / (1024 * 1024),
                        'data_type': 'pois',
                        'count': len(data)
                    })
            except:
                continue
        
        return info

def show_traffic_map():
    """Hiển thị bản đồ giao thông TP.HCM với nhiều tùy chọn"""
    st.markdown("""
    <div style="text-align: center; padding: 20px; background: linear-gradient(135deg, #1E90FF 0%, #00BFFF 100%);
                border-radius: 10px; margin-bottom: 30px;">
        <h1 style="color: white; margin-bottom: 10px;">🗺️ BẢN ĐỒ GIAO THÔNG TP.HCM</h1>
        <p style="color: white; font-size: 18px;"><i>Tải và hiển thị dữ liệu đường phố và địa điểm từ OSM</i></p>
    </div>
    """, unsafe_allow_html=True)
    
    # Khởi tạo ứng dụng
    app = HCMTrafficMap()
    
    # Sidebar với các tùy chọn
    st.sidebar.header("⚙️ TÙY CHỌN DỮ LIỆU")
    
    # Tab chính
    tab_main, tab_poi, tab_cache = st.sidebar.tabs(["🗺️ Bản đồ", "🎯 Địa điểm", "💾 Cache"])
    
    with tab_main:
        # Chọn phương thức tải dữ liệu
        data_source = st.selectbox(
            "Nguồn dữ liệu:",
            ["Tải từ OpenStreetMap", "Tải từ file", "Dữ liệu mẫu"]
        )
        
        use_cache = st.checkbox("Sử dụng cache", value=True, help="Sử dụng dữ liệu đã cache để tải nhanh hơn")
        
        edges = None
        landmarks = None
        pois = None
        
        if data_source == "Tải từ OpenStreetMap":
            st.subheader("🌍 Tùy chọn OSM")
            
            # Chọn khu vực
            area_options = list(app.areas.keys())
            selected_area = st.selectbox(
                "Chọn khu vực:",
                area_options,
                index=0,
                help="Chọn khu vực cần tải dữ liệu"
            )
            
            # Hiển thị thông tin khu vực
            if selected_area in app.areas:
                st.info(f"📋 {app.areas[selected_area]['description']}")
            
            # Chọn loại mạng lưới
            network_options = list(app.network_types.keys())
            selected_network = st.selectbox(
                "Loại đường:",
                network_options,
                index=0,
                help="Chọn loại mạng lưới đường cần tải"
            )
            
            # Thêm điểm mốc
            add_landmarks = st.checkbox(
                "Thêm điểm mốc quan trọng",
                value=True,
                help="Thêm các điểm mốc quan trọng vào bản đồ"
            )
            
            # Nút tải dữ liệu
            if st.button("🌐 Tải dữ liệu từ OSM", type="primary", use_container_width=True):
                with st.spinner(f"Đang tải dữ liệu {selected_area}..."):
                    network_type = app.network_types[selected_network]
                    edges, landmarks = app.load_roads(selected_area, network_type, add_landmarks, use_cache)
                    st.success(f"✅ Đã tải {len(edges) if edges is not None else 0} tuyến đường")
        
        elif data_source == "Tải từ file":
            st.subheader("📁 Tải file dữ liệu")
            
            uploaded_file = st.file_uploader(
                "Chọn file dữ liệu:",
                type=['geojson', 'json', 'csv'],
                help="Hỗ trợ GeoJSON, JSON, CSV"
            )
            
            if uploaded_file is not None:
                if st.button("📊 Xử lý file dữ liệu", type="primary", use_container_width=True):
                    with st.spinner(f"Đang đọc file {uploaded_file.name}..."):
                        edges, landmarks = app.load_custom_data(uploaded_file)
        
        else:  # Dữ liệu mẫu
            st.info("📊 Sử dụng dữ liệu mẫu để demo")
            if st.button("🎨 Tải dữ liệu mẫu", type="secondary", use_container_width=True):
                edges = app._create_sample_data()
                landmarks = app._get_landmarks_in_area(app.areas["Trung tâm Quận 1"]["bbox"])
    
    with tab_poi:
        st.subheader("🎯 Quản lý địa điểm (POIs)")
        
        # Chọn khu vực cho POIs
        area_options = list(app.areas.keys())
        selected_poi_area = st.selectbox(
            "Chọn khu vực cho POIs:",
            area_options,
            index=0,
            key="poi_area"
        )
        
        # Chọn danh mục POIs
        selected_categories = st.multiselect(
            "Chọn danh mục địa điểm:",
            options=list(app.poi_categories.keys()),
            default=["education", "health", "shopping"],
            help="Chọn các loại địa điểm cần crawl"
        )
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🌐 Crawl POIs từ OSM", type="primary", use_container_width=True):
                with st.spinner(f"Đang crawl POIs cho {selected_poi_area}..."):
                    pois = app.crawl_pois(selected_poi_area, selected_categories, use_cache)
                    if pois is not None and not pois.empty:
                        st.success(f"✅ Đã crawl {len(pois)} địa điểm")
                    else:
                        st.warning("Không tìm thấy địa điểm nào")
        
        with col2:
            if st.button("📁 Tải POIs từ cache", type="secondary", use_container_width=True):
                pois = app.load_cached_pois(selected_poi_area)
                if pois is not None and not pois.empty:
                    st.success(f"✅ Đã tải {len(pois)} địa điểm từ cache")
                else:
                    st.warning("Không có dữ liệu POIs trong cache")
    
    with tab_cache:
        st.subheader("💾 Quản lý Cache")
        
        cache_info = app.get_cache_info()
        
        st.metric("Tổng số file cache", cache_info["total_files"])
        
        if cache_info["files"]:
            st.write("**Danh sách file cache:**")
            for file_info in cache_info["files"]:
                with st.expander(f"📄 {file_info.get('filename', 'Unknown')}"):
                    if 'area_name' in file_info:
                        st.write(f"**Khu vực:** {file_info.get('area_name')}")
                        st.write(f"**Loại:** {file_info.get('network_type', 'N/A')}")
                        st.write(f"**Số lượng:** {file_info.get('total_roads', 0)} tuyến đường")
                    else:
                        st.write(f"**Loại:** {file_info.get('data_type', 'Unknown')}")
                        st.write(f"**Số lượng:** {file_info.get('count', 0)} items")
                    st.write(f"**Kích thước:** {file_info.get('size_mb', 0):.2f} MB")
        
        col_clear1, col_clear2 = st.columns(2)
        
        with col_clear1:
            if st.button("🗑️ Xóa tất cả cache", type="secondary", use_container_width=True):
                cache_files = list(app.cache_dir.glob("*.json"))
                for file in cache_files:
                    try:
                        os.remove(file)
                    except:
                        pass
                st.success("✅ Đã xóa tất cả cache")
                st.rerun()
        
        with col_clear2:
            if st.button("🔄 Làm mới cache", type="secondary", use_container_width=True):
                st.rerun()
    
    # Hiển thị thông tin và bản đồ
    if edges is not None:
        # Thống kê
        stats = app.get_statistics(edges)
        
        st.subheader("📊 Thống kê dữ liệu")
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Số tuyến đường", stats.get("total_roads", 0))
        with col2:
            total_length = stats.get("total_length", 0)
            st.metric("Tổng chiều dài", f"{total_length:.0f}m")
        with col3:
            unique_roads = stats.get("unique_roads", 0)
            st.metric("Số đường riêng", unique_roads)
        with col4:
            st.metric("Khu vực", stats.get("area", "Không xác định"))
        
        # Hiển thị phân bố loại đường
        if 'highway_types' in stats and stats['highway_types']:
            st.subheader("📈 Phân bố loại đường")
            
            highway_df = pd.DataFrame(
                list(stats['highway_types'].items()),
                columns=['Loại đường', 'Số lượng']
            )
            
            col_chart1, col_chart2 = st.columns(2)
            
            with col_chart1:
                st.bar_chart(highway_df.set_index('Loại đường'))
            
            with col_chart2:
                st.dataframe(highway_df, use_container_width=True)
        
        # Tạo và hiển thị bản đồ
        st.subheader("🗺️ Bản đồ giao thông")
        
        # Tùy chọn hiển thị bản đồ
        map_title = st.text_input(
            "Tiêu đề bản đồ:",
            f"Bản đồ {stats.get('area', 'TP.HCM')}",
            key="map_title"
        )
        
        # Tiến trình tạo bản đồ
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        status_text.text("🎨 Đang tạo bản đồ...")
        progress_bar.progress(30)
        
        traffic_map = app.create_traffic_map(edges, landmarks, pois, map_title)
        
        status_text.text("🖥️ Đang hiển thị bản đồ...")
        progress_bar.progress(70)
        
        if traffic_map:
            # Hiển thị bản đồ
            st_folium(traffic_map, width=1200, height=600, returned_objects=[])
            
            progress_bar.progress(100)
            status_text.text("✅ Hoàn thành!")
            
            # Thêm thông tin hữu ích
            with st.expander("📝 Thông tin bổ sung"):
                st.markdown(f"""
                ### 💡 Hướng dẫn sử dụng:
                - **Click vào đường** để xem thông tin chi tiết
                - **Click vào địa điểm** để xem thông tin địa điểm
                - **Kéo và zoom** để di chuyển trên bản đồ
                - **Sử dụng layer control** (góc trên bên phải) để chuyển đổi loại bản đồ
                - **Các điểm đỏ** là các điểm mốc quan trọng
                
                ### 🎨 Màu sắc đường:
                - **Đỏ**: Đường cao tốc
                - **Cam**: Đường chính
                - **Vàng**: Đường phụ
                - **Xanh lá**: Đường địa phương
                - **Xanh dương**: Đường dân cư
                
                ### 🎯 Màu sắc địa điểm:
                - **Xanh dương**: Giáo dục (trường học, đại học)
                - **Đỏ**: Y tế (bệnh viện, phòng khám)
                - **Xanh lá**: Giao thông (trạm xe buýt, nhà ga)
                - **Cam**: Mua sắm (siêu thị, trung tâm thương mại)
                - **Tím**: Ẩm thực (nhà hàng, quán cà phê)
                
                ### 📊 Dữ liệu:
                - **Nguồn**: OpenStreetMap (cập nhật liên tục)
                - **Độ chính xác**: Dữ liệu cộng đồng
                - **Ngày tải**: {stats.get("download_date", "Không xác định")}
                """)
            
            # Nút xuất dữ liệu
            st.subheader("📤 Xuất dữ liệu")
            
            export_col1, export_col2, export_col3 = st.columns(3)
            
            with export_col1:
                edges_clean = app.clean_edges_data(edges)
                edges_json = edges_clean.to_json()
                
                st.download_button(
                    label="⬇️ Tải GeoJSON (Đường)",
                    data=edges_json,
                    file_name="hcm_traffic_data.geojson",
                    mime="application/json",
                    use_container_width=True
                )
            
            with export_col2:
                if pois is not None and not pois.empty:
                    pois_json = pois.to_json()
                    st.download_button(
                        label="⬇️ Tải GeoJSON (Địa điểm)",
                        data=pois_json,
                        file_name="hcm_pois_data.geojson",
                        mime="application/json",
                        use_container_width=True
                    )
            
            with export_col3:
                csv_data = pd.DataFrame([stats]).to_csv(index=False)
                st.download_button(
                    label="⬇️ Tải CSV",
                    data=csv_data,
                    file_name="traffic_statistics.csv",
                    mime="text/csv",
                    use_container_width=True
                )
        
        else:
            st.error("Không thể tạo bản đồ từ dữ liệu hiện có")
        
        progress_bar.empty()
        status_text.empty()
    
    else:
        # Hiển thị hướng dẫn nếu chưa có dữ liệu
        st.info("""
        ### 👋 Chào mừng đến với Bản đồ Giao thông TP.HCM!
        
        **Để bắt đầu, vui lòng:**
        
        1. **Chọn nguồn dữ liệu** từ tab "🗺️ Bản đồ" trong sidebar
        2. **Cấu hình các tùy chọn** tải dữ liệu
        3. **Nhấn nút tải dữ liệu** để bắt đầu
        
        **Các nguồn dữ liệu có sẵn:**
        - 🌍 **OpenStreetMap**: Dữ liệu đường phố thời gian thực
        - 📁 **File upload**: Tải lên file GeoJSON/CSV của bạn
        - 🎨 **Dữ liệu mẫu**: Dữ liệu demo để làm quen
        
        **Tính năng mới:**
        - 🎯 **Crawl địa điểm**: Tải các địa điểm quan trọng (trường học, bệnh viện, trung tâm mua sắm, ...)
        - 💾 **Hệ thống cache**: Tự động lưu dữ liệu để tải nhanh hơn lần sau
        - 📊 **Quản lý cache**: Xem và xóa dữ liệu đã cache
        
        **Khu vực có sẵn:**
        - Trung tâm Quận 1
        - Quận 1 mở rộng
        - Quận 3
        - Quận 5 (Chợ Lớn)
        - Quận 1 & 3
        - Khu vực trung tâm TP.HCM
        """)
        
        # Hiển thị bản đồ mẫu để demo
        st.subheader("🗺️ Bản đồ mẫu")
        if st.button("🎯 Xem bản đồ mẫu nhanh", use_container_width=True):
            edges = app._create_sample_data()
            landmarks = app._get_landmarks_in_area(app.areas["Trung tâm Quận 1"]["bbox"])
            traffic_map = app.create_traffic_map(edges, landmarks, None, "Bản đồ mẫu TP.HCM")
            if traffic_map:
                st_folium(traffic_map, width=1200, height=600, returned_objects=[])
    
    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #666; font-size: 14px;'>"
        "🗺️ Bản đồ Giao thông TP.HCM | Dữ liệu từ OpenStreetMap | "
        "© " + datetime.now().strftime("%Y") + " | Phiên bản 4.0 với Cache API"
        "</div>",
        unsafe_allow_html=True
    )

# Chạy thử nếu được gọi trực tiếp
if __name__ == "__main__":
    show_traffic_map()