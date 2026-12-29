"""Stage 5 - shallow residual CNN (MCPDS feature extractor).

Paper: 5 convolutional layers, 2 pooling layers, 1 fully connected layer,
ResNet18-style blocks with batch norm + ReLU, max pooling and global average
pooling; the flattened output of residual block 4 (32,768 values) is the
image feature. Our reconstruction: 8 x 8 x 512 = 32,768.

TensorFlow is imported lazily so the web app and the static stages work
even on a machine without TensorFlow.
"""
from __future__ import annotations

FEATURE_LAYER = "res_block4_out"
INPUT_SHAPE = (256, 256, 1)


def _tf():
    import os
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf
    return tf


def build_cnn(n_classes: int):
    tf = _tf()
    L = tf.keras.layers

    def res_block(x, filters, stride, name):
        y = L.Conv2D(filters, 3, strides=stride, padding="same", use_bias=False, name=f"{name}_conv")(x)
        y = L.BatchNormalization(name=f"{name}_bn")(y)
        shortcut = x
        if stride != 1 or x.shape[-1] != filters:
            shortcut = L.Conv2D(filters, 1, strides=stride, use_bias=False, name=f"{name}_proj")(x)
            shortcut = L.BatchNormalization(name=f"{name}_proj_bn")(shortcut)
        y = L.Add(name=f"{name}_add")([y, shortcut])
        return L.ReLU(name=f"{name}_out")(y)

    inp = L.Input(shape=INPUT_SHAPE, name="ipm")
    x = L.Conv2D(64, 7, strides=2, padding="same", use_bias=False, name="stem_conv")(inp)   # conv 1
    x = L.BatchNormalization(name="stem_bn")(x)
    x = L.ReLU(name="stem_relu")(x)
    x = L.MaxPooling2D(3, strides=2, padding="same", name="pool1")(x)                       # pool 1
    x = res_block(x, 64, 1, "res_block1")                                                   # conv 2
    x = res_block(x, 128, 2, "res_block2")                                                  # conv 3
    x = res_block(x, 256, 2, "res_block3")                                                  # conv 4
    x = res_block(x, 512, 2, "res_block4")                                                  # conv 5 -> 8x8x512
    x = L.GlobalAveragePooling2D(name="gap")(x)                                             # pool 2
    x = L.Dropout(0.3, name="dropout")(x)
    out = L.Dense(n_classes, activation="softmax", name="fc_softmax")(x)                   # FC
    return tf.keras.Model(inp, out, name="mcpds_shallow_cnn")


def compile_cnn(model, lr: float = 1e-4):
    tf = _tf()
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def feature_extractor(model):
    """Model that maps an IPM to the flattened 32,768-d block-4 feature."""
    tf = _tf()
    feat = tf.keras.layers.Flatten(name="ipm_feature")(model.get_layer(FEATURE_LAYER).output)
    return tf.keras.Model(model.input, feat, name="mcpds_feature_extractor")


def to_input(ipms):
    """uint8 (N,256,256) or (256,256) -> float32 (N,256,256,1) in 0-1."""
    import numpy as np
    arr = np.asarray(ipms, dtype=np.float32) / 255.0
    if arr.ndim == 2:
        arr = arr[None]
    return arr[..., None]


def load_model(path: str):
    return _tf().keras.models.load_model(path, compile=False)


def grad_cam(model, ipm, class_index: int | None = None):
    """Grad-CAM heatmap (256x256, 0-1) from residual block 4 for one IPM."""
    tf = _tf()
    import numpy as np
    grad_model = tf.keras.Model(model.input, [model.get_layer(FEATURE_LAYER).output, model.output])
    x = tf.convert_to_tensor(to_input(ipm))
    with tf.GradientTape() as tape:
        conv_out, preds = grad_model(x, training=False)
        idx = int(tf.argmax(preds[0])) if class_index is None else class_index
        score = preds[:, idx]
    grads = tape.gradient(score, conv_out)
    weights = tf.reduce_mean(grads, axis=(0, 1, 2))
    cam = tf.nn.relu(tf.reduce_sum(conv_out[0] * weights, axis=-1)).numpy()
    if cam.max() > 0:
        cam = cam / cam.max()
    cam = tf.image.resize(cam[..., None], (256, 256), method="bilinear").numpy()[..., 0]
    return np.clip(cam, 0, 1), idx
