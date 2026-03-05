/* map.js - 国内专用：真实→导航只转一次 */
const PI = Math.PI;
const X_PI = (PI * 3000.0) / 180.0; // 用于百度BD-09转换的特殊PI值

/**
 * WGS84 转 GCJ-02（火星坐标系）
 * @param {number} lng - 经度
 * @param {number} lat - 纬度
 * @returns {[number, number]} GCJ-02坐标 [经度, 纬度]
 */
function wgs84ToGcj02(lng, lat) {
    // 中国大陆经纬度边界粗略判断
    if (lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271) {
        return [lng, lat];
    }

    const a = 6378245.0; // 长半轴
    const ee = 0.00669342162296594323; // 扁率

    let dLat = transformLat(lng - 105.0, lat - 35.0);
    let dLng = transformLon(lng - 105.0, lat - 35.0);
    const radLat = (lat / 180.0) * PI;
    let magic = Math.sin(radLat);
    magic = 1 - ee * magic * magic;
    const sqrtMagic = Math.sqrt(magic);
    dLat = (dLat * 180.0) / ((a * (1 - ee)) / (magic * sqrtMagic) * PI);
    dLng = (dLng * 180.0) / ((a / sqrtMagic) * Math.cos(radLat) * PI);
    const mgLat = lat + dLat;
    const mgLng = lng + dLng;
    return [mgLng, mgLat]; // 返回 [经度, 纬度]
}

/**
 * 转换纬度偏移量 (辅助函数)
 */
function transformLat(x, y) {
    let ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x));
    ret += (20.0 * Math.sin(6.0 * x * PI) + 20.0 * Math.sin(2.0 * x * PI)) * 2.0 / 3.0;
    ret += (20.0 * Math.sin(y * PI) + 40.0 * Math.sin(y / 3.0 * PI)) * 2.0 / 3.0;
    ret += (160.0 * Math.sin(y / 12.0 * PI) + 320 * Math.sin(y * PI / 30.0)) * 2.0 / 3.0;
    return ret;
}

/**
 * 转换经度偏移量 (辅助函数)
 */
function transformLon(x, y) {
    let ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x));
    ret += (20.0 * Math.sin(6.0 * x * PI) + 20.0 * Math.sin(2.0 * x * PI)) * 2.0 / 3.0;
    ret += (20.0 * Math.sin(x * PI) + 40.0 * Math.sin(x / 3.0 * PI)) * 2.0 / 3.0;
    ret += (150.0 * Math.sin(x / 12.0 * PI) + 300.0 * Math.sin(x / 30.0 * PI)) * 2.0 / 3.0;
    return ret;
}

/**
 * GCJ-02（火星坐标系） 转 BD-09 （百度坐标系）
 * @param {number} lng - GCJ-02经度
 * @param {number} lat - GCJ-02纬度
 * @returns {[number, number]} BD-09坐标 [经度, 纬度]
 */
function gcj02ToBd09(lng, lat) {
    const z = Math.sqrt(lng * lng + lat * lat) + 0.00002 * Math.sin(lat * X_PI);
    const theta = Math.atan2(lat, lng) + 0.000003 * Math.cos(lng * X_PI);
    const bdLng = z * Math.cos(theta) + 0.0065;
    const bdLat = z * Math.sin(theta) + 0.006;
    return [bdLng, bdLat]; // 返回 [经度, 纬度]
}

/* ===== 对外统一接口 ===== */

/**
 * 在百度地图打开位置
 * @param {string} latlon - 字符串形式的经纬度 "纬度, 经度"
 */
function openBaiduMap(latlon) {
    if (!latlon || latlon === '未获取') {
        alert('未获取到经纬度');
        return;
    }
    // 1. 拆分字符串，注意顺序：用户输入可能是 "纬度,经度"
    const [lat, lng] = latlon.split(',').map(v => parseFloat(v.trim())); // 此时 lat是纬度，lng是经度

    // 2. WGS84转GCJ-02 (参数顺序：经度, 纬度)
    const [gcjLng, gcjLat] = wgs84ToGcj02(lng, lat);

    // 3. GCJ-02转BD-09 (参数顺序：经度, 纬度)
    const [bdLng, bdLat] = gcj02ToBd09(gcjLng, gcjLat);

    // 4. 打开百度地图（百度API通常接受“纬度,经度”或“lat=纬度&lng=经度”，但此处Marker接口使用“纬度,经度”）
    // 确保URL参数顺序是 纬度,经度 (bdLat, bdLng)
    window.open(`https://api.map.baidu.com/marker?location=${bdLat},${bdLng}&title=目标位置&output=html`, '_blank');
}

/**
 * 在高德地图打开位置
 * @param {string} latlon - 字符串形式的经纬度 "纬度, 经度"
 */
function openGaodeMap(latlon) {
    if (!latlon || latlon === '未获取') {
        alert('未获取到经纬度');
        return;
    }
    // 1. 拆分字符串
    const [lat, lng] = latlon.split(',').map(v => parseFloat(v.trim())); // lat是纬度，lng是经度

    // 2. WGS84转GCJ-02 (参数顺序：经度, 纬度)
    const [gcjLng, gcjLat] = wgs84ToGcj02(lng, lat);

    // 3. 打开高德地图（高德地图URI的position参数是“经度,纬度”）
    window.open(`https://uri.amap.com/marker?position=${gcjLng},${gcjLat}&name=目标位置`, '_blank');
}