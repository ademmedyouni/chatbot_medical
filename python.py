import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.path import Path

# Création de la figure
fig, ax = plt.subplots(figsize=(12, 8))
ax.set_xlim(0, 12)
ax.set_ylim(0, 10)
ax.axis('off')

# Couleurs
user_color = '#FFCCCC'
conv_color = '#CCFFCC'
hist_color = '#CCCCFF'

# Table users
users_table = patches.Rectangle((1, 6), 3, 3, linewidth=2, edgecolor='black', facecolor=user_color)
ax.add_patch(users_table)
ax.text(2.5, 8.7, 'Table: users', fontsize=14, weight='bold', ha='center')
ax.text(2.5, 8.2, 'id (PK, INTEGER)', fontsize=10, ha='center')
ax.text(2.5, 7.7, 'username (TEXT, UNIQUE)', fontsize=10, ha='center')
ax.text(2.5, 7.2, 'password (TEXT)', fontsize=10, ha='center')

# Table conversations
conv_table = patches.Rectangle((6, 6), 3, 3, linewidth=2, edgecolor='black', facecolor=conv_color)
ax.add_patch(conv_table)
ax.text(7.5, 8.7, 'Table: conversations', fontsize=14, weight='bold', ha='center')
ax.text(7.5, 8.2, 'id (PK, INTEGER)', fontsize=10, ha='center')
ax.text(7.5, 7.7, 'user_id (FK, INTEGER)', fontsize=10, ha='center')
ax.text(7.5, 7.2, 'title (TEXT)', fontsize=10, ha='center')
ax.text(7.5, 6.7, 'timestamp (DATETIME)', fontsize=10, ha='center')

# Table history
hist_table = patches.Rectangle((3.5, 1), 5, 3, linewidth=2, edgecolor='black', facecolor=hist_color)
ax.add_patch(hist_table)
ax.text(6, 3.7, 'Table: history', fontsize=14, weight='bold', ha='center')
ax.text(6, 3.2, 'id (PK, INTEGER)', fontsize=10, ha='center')
ax.text(6, 2.7, 'conversation_id (FK, INTEGER)', fontsize=10, ha='center')
ax.text(6, 2.2, 'user_id (FK, INTEGER)', fontsize=10, ha='center')
ax.text(6, 1.7, 'question (TEXT)', fontsize=10, ha='center')
ax.text(6, 1.2, 'answer (TEXT)', fontsize=10, ha='center')

# Relations
# users -> conversations
ax.annotate('', xy=(4, 6.5), xytext=(2.5, 5.5),
            arrowprops=dict(arrowstyle='->', lw=2, color='red'))
ax.text(3.2, 5.8, '1 → n', fontsize=12, color='red')

# conversations -> history
ax.annotate('', xy=(6, 4.5), xytext=(7.5, 5.5),
            arrowprops=dict(arrowstyle='->', lw=2, color='blue'))
ax.text(6.8, 5, '1 → n', fontsize=12, color='blue')

# users -> history
ax.annotate('', xy=(4.5, 4), xytext=(2.5, 4.5),
            arrowprops=dict(arrowstyle='->', lw=2, color='green'))
ax.text(3.5, 4.2, '1 → n', fontsize=12, color='green')

# Légende
ax.text(10, 8, 'Légende:', fontsize=12, weight='bold')
ax.text(10, 7.5, 'PK = Primary Key', fontsize=10)
ax.text(10, 7.0, 'FK = Foreign Key', fontsize=10)
ax.text(10, 6.5, '1 → n = Relation One-to-Many', fontsize=10)

plt.title('Architecture de la Base de Données SQLite', fontsize=16, weight='bold')
plt.tight_layout()
plt.savefig('database_architecture.png', dpi=300, bbox_inches='tight')
plt.show()