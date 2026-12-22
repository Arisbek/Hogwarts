import cv2
import numpy as np

from .config import BLOCKS, PAGE, QUESTIONS, RADIUS, SETTINGS

QUALITY = SETTINGS["quality"]
SEARCH_SIZE = 1000


class BadPhoto(Exception):
    pass


def order_corners(points):
    points = np.array(points, np.float32).reshape(4, 2)
    center = points.mean(axis=0)
    angles = np.arctan2(points[:, 1] - center[1], points[:, 0] - center[0])
    points = points[np.argsort(angles)]
    start = np.argmin(points.sum(axis=1))
    points = np.roll(points, -start, axis=0)
    top = np.linalg.norm(points[1] - points[0]) + np.linalg.norm(points[2] - points[3])
    side = np.linalg.norm(points[3] - points[0]) + np.linalg.norm(points[2] - points[1])
    return np.roll(points, 1, axis=0) if top > side else points


def largest_quad(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
        hull = cv2.convexHull(contour)
        if cv2.contourArea(hull) < QUALITY["min_page_area"] * mask.size:
            continue
        for tolerance in (0.01, 0.02, 0.03, 0.04):
            quad = cv2.approxPolyDP(hull, tolerance * cv2.arcLength(hull, True), True)
            if len(quad) == 4 and cv2.contourArea(quad) > 0.93 * cv2.contourArea(hull):
                return quad.reshape(4, 2)
    return None


def find_page(image):
    scale = SEARCH_SIZE / max(image.shape[:2])
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 40, 120), np.ones((3, 3), np.uint8))
    quad = largest_quad(edges)
    if quad is None:
        bright = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        quad = largest_quad(cv2.morphologyEx(bright, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)))
    if quad is None:
        raise BadPhoto("Не найдены четыре угла листа. Положите лист на тёмную ровную поверхность и снимите его целиком.")
    height, width = gray.shape
    if (quad <= 2).any() or (quad[:, 0] >= width - 3).any() or (quad[:, 1] >= height - 3).any():
        raise BadPhoto("Лист обрезан краем кадра. Снимите лист целиком, чтобы были видны все четыре угла.")
    return order_corners(quad / scale)


def check_geometry(corners):
    sides = [float(np.linalg.norm(corners[i] - corners[(i + 1) % 4])) for i in range(4)]
    if max(sides[1], sides[3]) < QUALITY["min_page_side_px"]:
        raise BadPhoto("Слишком низкое разрешение. Снимите ближе и отправьте фото без сжатия.")
    ratio = max(max(sides[0], sides[2]) / min(sides[0], sides[2]), max(sides[1], sides[3]) / min(sides[1], sides[3]))
    if ratio > QUALITY["max_side_ratio"]:
        raise BadPhoto("Слишком большой наклон камеры. Снимите лист прямо сверху.")


def straighten(image, corners):
    width, height = PAGE
    target = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], np.float32)
    matrix = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(image, matrix, PAGE, flags=cv2.INTER_CUBIC), matrix


def sharpness(gray):
    half = cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(half, cv2.CV_64F).var())


def printed_circles(gray):
    half = cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    half = cv2.createCLAHE(2.0, (8, 8)).apply(half)
    r = RADIUS / 2
    found = cv2.HoughCircles(half, cv2.HOUGH_GRADIENT, 1, minDist=r * 1.8, param1=120, param2=11,
                             minRadius=int(r * 0.75), maxRadius=int(np.ceil(r * 1.3)))
    return np.empty((0, 2), np.float32) if found is None else found[0, :, :2] * 2


def estimate_shift(expected, found, limit=60, cell=6):
    votes = np.zeros((2 * limit // cell + 1,) * 2, np.float32)
    differences = (found[None] - expected[:, None]).reshape(-1, 2)
    differences = differences[(np.abs(differences) < limit).all(axis=1)]
    np.add.at(votes, tuple(((differences + limit) // cell).astype(int).T), 1)
    votes = cv2.blur(votes, (3, 3), borderType=cv2.BORDER_CONSTANT)
    best = np.array(np.unravel_index(votes.argmax(), votes.shape))
    return ((best + 0.5) * cell - limit).astype(np.float32)


def match(expected, found, radius):
    distances = np.linalg.norm(expected[:, None] - found[None], axis=2)
    nearest = distances.argmin(axis=1)
    return nearest, distances[np.arange(len(expected)), nearest] < radius


def flatten_curl(placed, found):
    x, y = (placed / np.array(PAGE, np.float32) * 2 - 1).T
    terms = np.stack([x ** i * y ** j for i in range(4) for j in range(4 - i)], axis=1)
    current = placed
    for _ in range(8):
        nearest, ok = match(current, found, RADIUS * 0.8)
        if ok.sum() < 100:
            break
        bend, *_ = np.linalg.lstsq(terms[ok], found[nearest[ok]] - placed[ok], rcond=None)
        current = (placed + terms @ bend).astype(np.float32)
    return current


def align(gray):
    expected = np.concatenate([q.centers for q in QUESTIONS])
    columns = np.concatenate([[q.column] * len(q.centers) for q in QUESTIONS])
    found = printed_circles(gray)
    if len(found) < 100:
        return None, 0.0, columns, np.zeros(len(expected), bool)
    placed = expected + estimate_shift(expected, found)
    nearest, ok = match(placed, found, RADIUS)
    if ok.sum() >= 100:
        matrix, _ = cv2.findHomography(expected[ok], found[nearest[ok]], cv2.RANSAC, 8)
        if matrix is not None:
            placed = cv2.perspectiveTransform(expected[None], matrix)[0]
            nearest, ok = match(placed, found, RADIUS * 0.8)
    refined = flatten_curl(placed, found)
    _, ok = match(refined, found, RADIUS * 0.5)
    return refined, float(ok.mean()), columns, ok


def locate_options(image):
    corners = find_page(image)
    check_geometry(corners)
    best = None
    for turn in (0, 2):
        page, matrix = straighten(image, np.roll(corners, turn, axis=0))
        gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
        if turn == 0 and sharpness(gray) < QUALITY["min_sharpness"]:
            raise BadPhoto("Фото размыто. Держите телефон неподвижно и дождитесь фокуса.")
        centers, share, columns, ok = align(gray)
        if best is None or share > best[3]:
            best = (page, gray, matrix, share, centers, columns, ok, np.roll(corners, turn, axis=0))
        if share > 0.85:
            break
    page, gray, matrix, share, centers, columns, ok, corners = best
    if centers is None or share < QUALITY["min_circles_found"]:
        raise BadPhoto("Кружки бланка не найдены на своих местах. Проверьте, что это бланк ОРТ, и переснимите.")
    for column in range(columns.max() + 1):
        if ok[columns == column].mean() < QUALITY["min_circles_in_column"]:
            first = next(q for q in QUESTIONS if q.column == column)
            last = [q for q in QUESTIONS if q.column == column][-1]
            raise BadPhoto(f"Часть листа не читается (блик, тень или изгиб): {BLOCKS[first.block]['name']}, вопросы {first.number}–{last.number}.")
    return page, gray, matrix, corners, centers, share
