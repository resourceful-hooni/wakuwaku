import plotly.graph_objects as go
import numpy as np

# Define nodes with better structured positioning and grouping
nodes = {
    # Main Components (top row)
    'MacBook Camera': {'pos': (1, 6), 'type': 'main', 'color': '#1FB8CD'},
    'Frontend': {'pos': (3, 6), 'type': 'main', 'color': '#1FB8CD'},
    'Backend': {'pos': (5, 6), 'type': 'main', 'color': '#1FB8CD'},
    'ESP32': {'pos': (7, 4), 'type': 'main', 'color': '#1FB8CD'},
    
    # Processing layer (middle)
    'Data Process': {'pos': (3, 4), 'type': 'processing', 'color': '#D2BA4C'},
    'Heartbeat Sync': {'pos': (5, 4), 'type': 'processing', 'color': '#D2BA4C'},
    
    # Sensors (right side, vertically aligned)
    'Heart Rate': {'pos': (9, 5), 'type': 'sensor', 'color': '#2E8B57'},
    'GSR Sensor': {'pos': (9, 4), 'type': 'sensor', 'color': '#2E8B57'},
    'Temperature': {'pos': (9, 3), 'type': 'sensor', 'color': '#2E8B57'},
    'EMG Sensor': {'pos': (9, 2), 'type': 'sensor', 'color': '#2E8B57'},
    
    # Feedback Outputs (bottom)
    'Haptic Feed': {'pos': (6, 2), 'type': 'feedback', 'color': '#DB4545'},
    'Thermo Feed': {'pos': (8, 2), 'type': 'feedback', 'color': '#DB4545'},
}

# Define connections with better flow structure
edges = [
    # Main data flow (horizontal)
    ('MacBook Camera', 'Frontend'),
    ('Frontend', 'Backend'),
    ('Backend', 'Data Process'),
    ('Data Process', 'Frontend'),  # Visual feedback loop
    
    # Backend to processing
    ('Backend', 'Heartbeat Sync'),
    
    # Sensor connections (all to ESP32)
    ('Heart Rate', 'ESP32'),
    ('GSR Sensor', 'ESP32'),
    ('Temperature', 'ESP32'),
    ('EMG Sensor', 'ESP32'),
    
    # ESP32 data flow
    ('ESP32', 'Backend'),
    ('Heartbeat Sync', 'ESP32'),
    
    # Feedback outputs
    ('ESP32', 'Haptic Feed'),
    ('ESP32', 'Thermo Feed'),
    
    # Special heartbeat sync loop (highlighted)
    ('Heart Rate', 'Heartbeat Sync'),
    ('Heartbeat Sync', 'Haptic Feed'),
]

# Create the plot with better background
fig = go.Figure()

# Add edges with arrows and better styling
for start, end in edges:
    x0, y0 = nodes[start]['pos']
    x1, y1 = nodes[end]['pos']
    
    # Calculate arrow position (80% along the line)
    arrow_x = x0 + 0.8 * (x1 - x0)
    arrow_y = y0 + 0.8 * (y1 - y0)
    
    # Calculate arrow direction
    dx = x1 - x0
    dy = y1 - y0
    
    # Special styling for heartbeat sync loop
    if (start == 'Heart Rate' and end == 'Heartbeat Sync') or \
       (start == 'Heartbeat Sync' and end == 'Haptic Feed'):
        line_color = '#DB4545'
        line_width = 4
        line_dash = 'dash'
    else:
        line_color = '#13343B'
        line_width = 3
        line_dash = 'solid'
    
    # Add main line
    fig.add_trace(go.Scatter(
        x=[x0, x1], y=[y0, y1],
        mode='lines',
        line=dict(color=line_color, width=line_width, dash=line_dash),
        showlegend=False,
        hoverinfo='skip'
    ))
    
    # Add arrowhead
    if dx != 0 or dy != 0:  # Avoid division by zero
        # Normalize direction vector
        length = np.sqrt(dx**2 + dy**2)
        dx_norm = dx / length
        dy_norm = dy / length
        
        # Arrow size
        arrow_size = 0.15
        
        # Arrow points
        arrow_x1 = arrow_x - arrow_size * (dx_norm + 0.5 * dy_norm)
        arrow_y1 = arrow_y - arrow_size * (dy_norm - 0.5 * dx_norm)
        arrow_x2 = arrow_x - arrow_size * (dx_norm - 0.5 * dy_norm)
        arrow_y2 = arrow_y - arrow_size * (dy_norm + 0.5 * dx_norm)
        
        fig.add_trace(go.Scatter(
            x=[arrow_x1, arrow_x, arrow_x2, arrow_x1],
            y=[arrow_y1, arrow_y, arrow_y2, arrow_y1],
            mode='lines',
            fill='toself',
            line=dict(color=line_color, width=1),
            fillcolor=line_color,
            showlegend=False,
            hoverinfo='skip'
        ))

# Add nodes with better styling
node_colors = []
node_sizes = []
node_text = []
x_pos = []
y_pos = []
hover_text = []

for node, props in nodes.items():
    x, y = props['pos']
    x_pos.append(x)
    y_pos.append(y)
    node_colors.append(props['color'])
    node_sizes.append(35 if props['type'] == 'main' else 30)
    node_text.append(node)
    
    # Create hover text based on type
    if props['type'] == 'main':
        hover_text.append(f"{node}<br>Main Component")
    elif props['type'] == 'sensor':
        hover_text.append(f"{node}<br>Sensor Input")
    elif props['type'] == 'processing':
        hover_text.append(f"{node}<br>Data Processing")
    else:
        hover_text.append(f"{node}<br>Feedback Output")

fig.add_trace(go.Scatter(
    x=x_pos, y=y_pos,
    mode='markers+text',
    marker=dict(
        size=node_sizes,
        color=node_colors,
        line=dict(width=3, color='#13343B')
    ),
    text=node_text,
    textposition='middle center',
    textfont=dict(color='#13343B', size=12, family='Arial Black'),
    hovertext=hover_text,
    hoverinfo='text',
    showlegend=False
))

# Add improved legend
legend_items = [
    ('Main Comp', '#1FB8CD'),
    ('Sensors', '#2E8B57'),
    ('Processing', '#D2BA4C'),
    ('Feedback', '#DB4545'),
    ('Sync Loop', '#DB4545')
]

for i, (label, color) in enumerate(legend_items):
    line_style = dict(dash='dash') if label == 'Sync Loop' else dict()
    fig.add_trace(go.Scatter(
        x=[None], y=[None],
        mode='markers+lines' if label == 'Sync Loop' else 'markers',
        marker=dict(size=18, color=color, line=dict(width=2, color='#13343B')),
        line=dict(color=color, width=4, **line_style) if label == 'Sync Loop' else None,
        name=label,
        showlegend=True
    ))

# Update layout with better styling
fig.update_layout(
    title='Wakuwaku System Architecture',
    title_font=dict(size=18, color='#13343B'),
    showlegend=True,
    legend=dict(
        orientation='h',
        yanchor='bottom',
        y=1.02,
        xanchor='center',
        x=0.5,
        font=dict(size=12, color='#13343B')
    ),
    xaxis=dict(
        showgrid=False,
        zeroline=False,
        showticklabels=False,
        range=[0, 10]
    ),
    yaxis=dict(
        showgrid=False,
        zeroline=False,
        showticklabels=False,
        range=[1, 7]
    ),
    plot_bgcolor='#F8F9FA',
    paper_bgcolor='white'
)

# Save the chart
fig.write_image('wakuwaku_architecture.png')
fig.write_image('wakuwaku_architecture.svg', format='svg')

print("Enhanced Wakuwaku system architecture diagram created successfully!")