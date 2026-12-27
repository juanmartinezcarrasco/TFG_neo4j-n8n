"""Autoencoder de aristas y cálculo de errores de reconstrucción con PyG."""

from __future__ import annotations

import math
import random

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.data import Data

try:
    from torch_geometric.nn import GATv2Conv, GINEConv, SAGEConv, TransformerConv
except Exception as exc:  # pragma: no cover
    GINEConv = None
    TransformerConv = None
    GATv2Conv = None
    SAGEConv = None
    PYG_IMPORT_ERROR = exc
else:
    PYG_IMPORT_ERROR = None

from scripts.gnn.config import SEED


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def select_conv_type() -> tuple[str, bool]:
    if PYG_IMPORT_ERROR is not None:
        raise RuntimeError(f"No se pudieron importar capas PyG: {PYG_IMPORT_ERROR!r}")
    if GINEConv is not None:
        return "GINEConv", True
    if TransformerConv is not None:
        return "TransformerConv", True
    if GATv2Conv is not None:
        return "GATv2Conv", True
    if SAGEConv is not None:
        return "EdgeAwareSAGEFallback", False
    raise RuntimeError("No hay capa PyG disponible.")


class EdgeAwareGraphAutoencoder(nn.Module):
    def __init__(self, node_dim: int, edge_dim: int, hidden_dim: int, embedding_dim: int, decoder_hidden_dim: int, dropout: float, conv_type: str):
        super().__init__()
        self.conv_type = conv_type
        self.uses_edge_attr_in_message_passing = conv_type in {"GINEConv", "TransformerConv", "GATv2Conv"}
        self.node_encoder = nn.Linear(node_dim, hidden_dim)
        self.input_norm = nn.LayerNorm(hidden_dim)
        self.dropout = nn.Dropout(dropout)
        if conv_type == "GINEConv":
            self.conv1 = GINEConv(nn=nn.Sequential(nn.Linear(hidden_dim, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, hidden_dim)), edge_dim=edge_dim)
            self.conv2 = GINEConv(nn=nn.Sequential(nn.Linear(hidden_dim, embedding_dim), nn.ReLU(), nn.Linear(embedding_dim, embedding_dim)), edge_dim=edge_dim)
        elif conv_type == "TransformerConv":
            self.conv1 = TransformerConv(hidden_dim, hidden_dim, heads=1, concat=False, edge_dim=edge_dim)
            self.conv2 = TransformerConv(hidden_dim, embedding_dim, heads=1, concat=False, edge_dim=edge_dim)
        elif conv_type == "GATv2Conv":
            self.conv1 = GATv2Conv(hidden_dim, hidden_dim, heads=1, concat=False, edge_dim=edge_dim)
            self.conv2 = GATv2Conv(hidden_dim, embedding_dim, heads=1, concat=False, edge_dim=edge_dim)
        elif conv_type == "EdgeAwareSAGEFallback":
            self.conv1 = SAGEConv(hidden_dim, hidden_dim)
            self.conv2 = SAGEConv(hidden_dim, embedding_dim)
        else:
            raise ValueError(conv_type)
        self.norm1 = nn.LayerNorm(hidden_dim)
        self.norm2 = nn.LayerNorm(embedding_dim)
        self.residual2 = nn.Linear(hidden_dim, embedding_dim) if hidden_dim != embedding_dim else nn.Identity()
        self.decoder = nn.Sequential(
            nn.Linear(embedding_dim * 4, decoder_hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(decoder_hidden_dim, decoder_hidden_dim),
            nn.ReLU(),
            nn.Linear(decoder_hidden_dim, edge_dim),
        )

    def _conv(self, conv, x, edge_index, edge_attr):
        if self.conv_type == "EdgeAwareSAGEFallback":
            return conv(x, edge_index)
        return conv(x, edge_index, edge_attr)

    def encode(self, x, edge_index, edge_attr):
        h = self.input_norm(self.node_encoder(x))
        h1 = self._conv(self.conv1, h, edge_index, edge_attr)
        h1 = self.norm1(F.relu(h1 + h))
        h1 = self.dropout(h1)
        h2 = self._conv(self.conv2, h1, edge_index, edge_attr)
        return self.norm2(F.relu(h2 + self.residual2(h1)))

    def decode_edges(self, z, score_edge_index):
        src = score_edge_index[0]
        dst = score_edge_index[1]
        z_src = z[src]
        z_dst = z[dst]
        return self.decoder(torch.cat([z_src, z_dst, torch.abs(z_src - z_dst), z_src * z_dst], dim=1))

    def forward(self, x, edge_index, edge_attr, score_edge_index):
        z = self.encode(x, edge_index, edge_attr)
        return self.decode_edges(z, score_edge_index)


def reconstruction_errors(model: EdgeAwareGraphAutoencoder, data: Data, edge_index: torch.Tensor, edge_attr: torch.Tensor, batch_size: int = 32768) -> np.ndarray:
    model.eval()
    all_errors = []
    with torch.no_grad():
        z = model.encode(data.x, data.edge_index, data.edge_attr)
        for start in range(0, int(edge_index.shape[1]), batch_size):
            end = min(start + batch_size, int(edge_index.shape[1]))
            pred = model.decode_edges(z, edge_index[:, start:end])
            target = edge_attr[start:end]
            all_errors.append(torch.mean((pred - target) ** 2, dim=1).cpu())
    return torch.cat(all_errors).numpy().astype(np.float64)


def fit_autoencoder(data: Data, args, conv_type: str) -> tuple[EdgeAwareGraphAutoencoder, dict]:
    """Entrena el modelo y recupera el estado con menor pérdida de validación."""
    model = EdgeAwareGraphAutoencoder(
        node_dim=int(data.x.shape[1]),
        edge_dim=int(data.train_score_edge_attr.shape[1]),
        hidden_dim=args.hidden_dim,
        embedding_dim=args.embedding_dim,
        decoder_hidden_dim=args.decoder_hidden_dim,
        dropout=args.dropout,
        conv_type=conv_type,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate, weight_decay=1e-5)
    criterion = nn.SmoothL1Loss()
    best_state = None
    best_val = math.inf
    patience_left = args.patience
    train_losses: list[float] = []
    val_losses: list[float] = []
    best_epoch = 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        optimizer.zero_grad()
        pred = model(data.x, data.edge_index, data.edge_attr, data.train_score_edge_index)
        loss = criterion(pred, data.train_score_edge_attr)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        model.eval()
        with torch.no_grad():
            val_pred = model(data.x, data.edge_index, data.edge_attr, data.val_score_edge_index)
            val_loss = criterion(val_pred, data.val_score_edge_attr)
        train_loss = float(loss.item())
        valid_loss = float(val_loss.item())
        train_losses.append(train_loss)
        val_losses.append(valid_loss)
        if valid_loss < best_val:
            best_val = valid_loss
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            patience_left = args.patience
        else:
            patience_left -= 1
        if epoch % 5 == 0 or epoch == 1:
            print(f"epoch={epoch} train_loss={train_loss:.6f} val_loss={valid_loss:.6f}")
        if patience_left <= 0:
            break
    if best_state:
        model.load_state_dict(best_state)
    return model, {
        "train_losses": train_losses,
        "val_losses": val_losses,
        "best_epoch": best_epoch,
        "best_val_loss": best_val,
    }
