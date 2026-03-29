"""
Analytics Dashboard Module

This module takes the structured feedback records we saved in the SQLite database
and turns them into visual data (charts and tables) using Pandas and Plotly. 

By keeping our visualization logic separated in this file, we ensure the main app.py
stays clean and focused just on layout. 
"""

import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

def render_sentiment_trend(records: list[dict]) -> go.Figure:
    """
    Creates a line chart tracking the daily average sentiment and a 7-day rolling average.
    
    Args:
        records (list[dict]): A list of all feedback records from the database.
        
    Returns:
        go.Figure: A Plotly chart object ready to be displayed in Streamlit.
    """
    # Create a Pandas DataFrame. Think of a DataFrame as an Excel spreadsheet in code.
    df = pd.DataFrame(records)
    
    # df.empty checks if the spreadsheet has zero rows.
    # If there is no data at all, return a blank canvas with a friendly message.
    if df.empty:
        # Create a new, completely blank Figure (chart container)
        fig = go.Figure()
        # Add a text box to the middle of the empty chart explaining why it's empty
        fig.add_annotation(text="No data yet. Submit voice feedback to begin tracking.",
                           xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
        return fig
        
    # Pandas is great at working with Dates. Right now, the timestamp is just a string of text.
    # pd.to_datetime() magically converts that text into a format Python understands as time.
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # We don't want to plot every single second; we just want the over-all Day.
    # .dt.date drops the hours and minutes, leaving us with just the day (e.g. 2026-03-29).
    df['date'] = df['timestamp'].dt.date
    
    # Getting the Daily Average:
    # 1. We .groupby('date') which puts all records from the same day into a little pile.
    # 2. We ask for the ['sentiment_score'] column for those piles.
    # 3. We calculate the .mean() (mathematical average).
    # 4. We .reset_index() to turn this math back into a normal DataFrame we can plot.
    daily_mean = df.groupby('date')['sentiment_score'].mean().reset_index()
    
    # Sort dates chronologically (oldest first) so our line chart goes from left to right normally.
    daily_mean = daily_mean.sort_values('date')
    
    # Creating a "Smoothed" Trend Line:
    # Daily averages jump up and down radically. A 7-day rolling average looks at the last 7 days
    # and averages those, making a smooth, curving line that highlights the *real* trend.
    daily_mean['rolling_7d'] = daily_mean['sentiment_score'].rolling(window=7, min_periods=1).mean()
    
    # Initialize the Plotly Figure (the empty chart container we are about to draw on)
    fig = go.Figure()
    
    # DRAW LINE 1: Add the raw daily average line
    # We make this light grey and thin, so it's visible but stays in the background.
    fig.add_trace(go.Scatter(
        x=daily_mean['date'], 
        y=daily_mean['sentiment_score'],
        mode='lines',
        name='Daily Average',
        line=dict(color='lightgrey', width=2)
    ))
    
    # Add the smoothed 7-day rolling average line (bold green, the main focus)
    fig.add_trace(go.Scatter(
        x=daily_mean['date'], 
        y=daily_mean['rolling_7d'],
        mode='lines',
        name='7-Day Trend',
        line=dict(color='green', width=4)
    ))
    
    # Add horizontal reference lines to help the user immediately understand the Y-axis scale
    fig.add_hline(y=-0.5, line_dash='dash', line_color='red', annotation_text='Concerning (-0.5)')
    fig.add_hline(y=0.0, line_dash='dash', line_color='grey', annotation_text='Neutral (0.0)')
    
    # Configure the chart aesthetics (Title and locked Y-Axis from -1.0 to +1.0)
    fig.update_layout(
        title='Citizen Sentiment Trend (90 Days)',
        yaxis_range=[-1.0, 1.0],
        plot_bgcolor='rgba(0,0,0,0)'  # Transparent background
    )
    
    return fig

def render_category_pie(records: list[dict], urgency_filter: str = 'All') -> go.Figure:
    """
    Creates a pie chart showing the breakdown of feedback by government sector categories.
    
    Args:
        records (list[dict]): Database records.
        urgency_filter (str): E.g., 'All', 'High', 'Medium', 'Low'.
    """
    df = pd.DataFrame(records)
    
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data for this filter", showarrow=False)
        return fig
        
    # The officer in Streamlit can click a drop down to filter the entire dashboard by Urgency.
    # If they selected something specific (like "High"), we filter the spreadsheet down.
    if urgency_filter != 'All':
        # This keeps only rows where the 'urgency' column matches the chosen filter
        df = df[df['urgency'] == urgency_filter]
        
        # If the filter removed all rows (e.g. they asked for "Low" but we only have "High" complaints)
        if df.empty:
            fig = go.Figure()
            fig.add_annotation(text="No data for this filter", showarrow=False)
            return fig
            
    # Count how many complaints fall into each Category
    # .value_counts() literally just counts them: Health=10, Water=3, Security=5.
    # .reset_index() packages those counts back into a neat table format for Plotly.
    category_counts = df['category'].value_counts().reset_index()
    
    # We rename the column headers so Plotly knows exactly what to plot
    category_counts.columns = ['category', 'count']
    
    # Keeping Colors Consistent!
    # If Health was blue one day and red the next, the user would get confused.
    # We hardcode exact Hex-Colors so 'Health' is ALWAYS dark green across all charts.
    color_map = {
        'Health': '#2D6A4F',       # Dark Green
        'Water': '#52B788',        # Teal/Aquamarine
        'Education': '#1E88E5',    # Blue
        'Security': '#E53935',     # Red
        'Infrastructure': '#FB8C00',# Orange
        'Other': '#9E9E9E'         # Grey
    }
    
    # Build the Pie chart using plotly.express (px) which is a shortcut to making fast charts
    fig = px.pie(
        category_counts,            # the data to use
        names='category',           # what each slice is called
        values='count',             # the sizes of the slices
        color='category',           # what dictates the color
        color_discrete_map=color_map, # strictly apply our custom color dictionary from above
        title='Feedback by Sector'
    )
    
    # update_traces(hole=0.4) punches out the middle, transforming the Pie into a Donut!
    # A donut chart is often cleaner looking than a massive solid pie on modern dashboards.
    fig.update_traces(hole=0.4, textinfo='percent+label')
    # Since we printed the label right on the slice, we don't need a bulky legend box next to it.
    fig.update_layout(showlegend=False)

    
    return fig

def render_urgency_bar(records: list[dict]) -> go.Figure:
    """
    Creates a horizontal bar chart showing the volume of High vs Medium vs Low urgency issues.
    """
    df = pd.DataFrame(records)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data yet", showarrow=False)
        return fig
        
    # Count how many records belong to each urgency level (e.g. 50 Low, 12 Medium, 5 High)
    urgency_counts = df['urgency'].value_counts().reset_index()
    urgency_counts.columns = ['urgency', 'count']
    
    # Map colors to intuitively match the danger level! 
    color_map = {
        'Low': 'green',
        'Medium': 'orange',
        'High': 'red'
    }
    
    # Generate the bar chart
    fig = px.bar(
        urgency_counts,
        x='count',                  # The length of the bar is the number of reports
        y='urgency',                # The label on the side of the bar is the Urgency Level
        color='urgency',            # Apply our colors
        color_discrete_map=color_map,
        orientation='h',            # 'h' means the bars grow Horizontally left-to-right (instead of vertically up)
        title='Feedback Volume by Urgency Level'
    )
    
    # Hide the y-axis title ("urgency") because seeing "High" and "Low" labels is self-explanatory enough
    fig.update_layout(yaxis_title=None, xaxis_title="Number of Reports", showlegend=False)

    
    return fig

def render_high_urgency_table(records: list[dict]) -> pd.DataFrame:
    """
    Filters for only 'High' urgency complaints that an officer has NOT yet reviewed.
    This creates an action-oriented "Inbox" of critical issues.
    
    Returns:
        pd.DataFrame: A formatted pandas dataframe ready to be displayed as a Streamlit table.
    """
    df = pd.DataFrame(records)
    
    # Define exactly the columns Streamlit will show to the user
    target_columns = ['Timestamp', 'Location', 'Category', 'Sentiment Score', 'Summary']
    
    if df.empty:
        # Return an empty dataframe with just the headers so the table doesn't break
        return pd.DataFrame(columns=target_columns)
        
    # Filter for items that are HIGH urgency AND where is_reviewed is still 0 (False)
    high_urgents = df[(df['urgency'] == 'High') & (df['is_reviewed'] == 0)].copy()
    
    if high_urgents.empty:
        return pd.DataFrame(columns=target_columns)
        
    # Sort to show the newest emergencies at the very top
    high_urgents['timestamp'] = pd.to_datetime(high_urgents['timestamp'])
    high_urgents = high_urgents.sort_values('timestamp', ascending=False)
    
    # Standardize how date strings look
    high_urgents['timestamp'] = high_urgents['timestamp'].dt.strftime('%Y-%m-%d %H:%M')
    
    # Rename the database column names to pretty, human-readable names for the table UI
    high_urgents = high_urgents.rename(columns={
        'timestamp': 'Timestamp',
        'location': 'Location',
        'category': 'Category',
        'sentiment_score': 'Sentiment Score',
        'summary_en': 'Summary'
    })
    
    # Slice the dataframe to ONLY include our target visual columns
    return high_urgents[target_columns]
