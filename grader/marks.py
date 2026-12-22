import cv2
import numpy as np

from .config import RADIUS, SETTINGS

EMPTY = "empty"
CIRCLE = "circle"
SQUARE = "square"
UNRECOGNIZED = "unrecognized"

BINARIZE = SETTINGS["binarize"]
FILL = SETTINGS["fill"]
SHAPE = SETTINGS["shape"]


def binarize(gray):
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV,
                                BINARIZE["block_size"], BINARIZE["offset"])
    return cv2.medianBlur(ink, BINARIZE["noise_filter"])


def crop(image, center, half):
    return cv2.getRectSubPix(image, (2 * half + 1, 2 * half + 1), (float(center[0]), float(center[1])))


def fill_ratio(ink, center):
    half = int(np.ceil(RADIUS))
    disc = np.zeros((2 * half + 1, 2 * half + 1), np.uint8)
    cv2.circle(disc, (half, half), int(round(RADIUS * FILL["disc"])), 255, -1)
    return float((crop(ink, center, half)[disc > 0] > 127).mean())


def isolate_mark(ink, center):
    half = int(round(RADIUS * SHAPE["window"]))
    mark = (crop(ink, center, half) > 127).astype(np.uint8) * 255
    mark = cv2.copyMakeBorder(mark, 12, 12, 12, 12, cv2.BORDER_CONSTANT)
    return cv2.morphologyEx(mark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))


def describe(mark):
    contours, _ = cv2.findContours(mark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(contour)
    width, height = cv2.minAreaRect(contour)[1]
    if area < 1 or min(width, height) < 1:
        return None
    return {
        "extent": area / (width * height),
        "circularity": 4 * np.pi * area / cv2.arcLength(contour, True) ** 2,
        "aspect": max(width, height) / min(width, height),
    }


def hough_circle(mark):
    smooth = cv2.GaussianBlur(mark, (5, 5), 0)
    return cv2.HoughCircles(smooth, cv2.HOUGH_GRADIENT, 1, minDist=mark.shape[0], param1=100, param2=14,
                            minRadius=int(RADIUS * 0.7), maxRadius=int(RADIUS * 1.4)) is not None


def classify(mark):
    d = describe(mark)
    if d is None or d["aspect"] > SHAPE["max_aspect"]:
        return UNRECOGNIZED, d
    if d["extent"] >= SHAPE["square_extent"]:
        return SQUARE, d
    low, high = SHAPE["circle_extent"]
    if low <= d["extent"] < high and (d["circularity"] >= SHAPE["circle_circularity"] or hough_circle(mark)):
        return CIRCLE, d
    return UNRECOGNIZED, d


def read_mark(ink, center):
    fill = fill_ratio(ink, center)
    if fill < FILL["threshold"]:
        return EMPTY, fill, None
    shape, descriptors = classify(isolate_mark(ink, center))
    return shape, fill, descriptors
