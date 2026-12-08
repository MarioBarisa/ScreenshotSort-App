from pathlib import Path
import joblib
from encoder import encode_image


def predict_image(image_path, classifier):
    vector = encode_image(image_path)
    probabilities = classifier.predict_proba([vector])[0]
    best_index = probabilities.argmax()

    prediction=str(classifier.classes_[best_index])
    probability = float(probabilities[best_index])

    return prediction, probability

def main():
    directory = Path(__file__).resolve().parent
    classifier = joblib.load(directory/"classifier.joblib")
    test_dir = directory / "test_samples_extra"

    for image_path in sorted(test_dir.iterdir()):
        if not image_path.is_file() or image_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue

        vector = encode_image(image_path)
        probabilities = classifier.predict_proba([vector])[0]
        best_index = probabilities.argmax()

        prediction = classifier.classes_[best_index]
        probability = probabilities[best_index]

        print(f"{image_path.name}: {prediction} ({probability:.1%})")

if __name__ == '__main__':
    main()

